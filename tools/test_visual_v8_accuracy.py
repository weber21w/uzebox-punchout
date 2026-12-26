#!/usr/bin/env python3
"""Live cuzebox visual & accuracy verification for triplet-60fps-v8.

Verifies on SLOW SD against the real packaged PUNCHOUT.UZE:
  1. Authentic NES Mac lateral dodge (Left & Right normal + early-return cancel):
     exact frame-by-frame (po_mac, po_mac_x) match vs NES Bank $0B cmd=5 / cmd=3,
     plus live cuzebox screenshots of startup, mid-turn, lean, peak, and return.
  2. Glass Joe (M00) Round-1 LOW guard (192/194/196), code 21 extended hook/uppercut
     (a1=26, previously unmapped!), and zero active-combat raster gaps / po_missed.
  3. Von Kaiser (M01) Round-1 LOW guard, code 22 HIGH-guard transition & extended jab
     (a1=14), and code 23 extended uppercut (a1=26, previously unmapped!).
  4. Referee count poses (po_mac=55..78) reconstructing the 22-row Mac-at-rear footer
     cleanly at runtime after stripping 506 redundant rows in Bank 0.
  5. Cartridge-wide structural audit verifying every updated fight (0..13) and entrance
     movie (53..80, 82..95) maps all v8 extended-fist & guard selectors and Mac dodge
     directory slots 108..111 cleanly.
"""
import argparse
import json
import shutil
import struct
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image
from pose_avr_test_cpu import load
from probe_128k_round_buffers import resource
from test_triplet_hardware import Client

ROOT = Path(__file__).resolve().parents[1]
CUZEBOX = '/home/datastream/dev/cuzebox-ex/cuzebox'

# Authentic NES Bank $0B dodge sequences indexed by mt (after StartAction -> decrement)
# Left dodge (cmd=5): normal starts mt=34 -> counts 33..1
EXP_LEFT_NORMAL = {
    34: (0, 0), 33: (0, 0), 32: (0, -1), 31: (0, -1),
    30: (25, -3), 29: (25, -3), 28: (25, -4), 27: (25, -6), 26: (25, -9),
    25: (108, -14), 24: (108, -14), 23: (5, -19), 22: (5, -19),
    **{mt: (109, -23) for mt in range(13, 22)},
    12: (0, -16), 11: (0, -16), 10: (0, -16),
    9: (25, -14), 8: (25, -14), 7: (25, -13), 6: (25, -12),
    5: (25, -10), 4: (25, -8), 3: (25, -5), 2: (108, 0), 1: (108, 0),
}
EXP_RIGHT_NORMAL = {
    35: (0, 0), 34: (0, 0), 33: (0, 1), 32: (0, 1),
    31: (25, 3), 30: (25, 3), 29: (25, 4), 28: (25, 5), 27: (25, 7),
    26: (82, 14), 25: (82, 14), 24: (6, 19), 23: (6, 19),
    **{mt: (110, 23) for mt in range(14, 23)},
    13: (111, 16), 12: (111, 16), 11: (111, 16),
    10: (25, 14), 9: (25, 14), 8: (25, 13), 7: (25, 13),
    6: (25, 12), 5: (25, 10), 4: (25, 8), 3: (25, 5), 2: (82, 0), 1: (82, 0),
}
EXP_LEFT_CANCEL = {5: (0, -16), 4: (25, -12), 3: (25, -6), 2: (108, 0), 1: (108, 0)}
EXP_RIGHT_CANCEL = {7: (111, 16), 6: (25, 13), 5: (25, 10), 4: (25, 8), 3: (25, 5), 2: (82, 0), 1: (82, 0)}


def audit_cartridge_assets(uze_path: Path):
    cart = uze_path.read_bytes()
    # Check Bank-0 Mac directory slots 108..111 and 55..78 height=66 across ALL 14 fights and 42 movies!
    expected_dodge_heights = {108: (154, 61), 109: (154, 61), 110: (154, 61), 111: (155, 60)}
    for idx in list(range(14)) + list(range(53, 81)) + list(range(82, 96)):
        raw = resource(cart, idx)
        if idx < 14:
            off = 0
        elif idx >= 82:
            off = 1024
        else:
            stage = struct.unpack_from('<H', raw, 288)[0]
            off = stage * 512 + 1024
        for slot, (exp_orig, exp_h) in expected_dodge_heights.items():
            at, orig, h = struct.unpack_from('<HBB', raw, off + slot * 4)
            assert 548 <= at and at + h <= 548 + 3738 and (orig, h) == (exp_orig, exp_h), (
                f'Bad Mac dodge slot {slot} in res {idx}: {(at, orig, h)}'
            )
        for slot in range(55, 79):
            at, orig, h = struct.unpack_from('<HBB', raw, off + slot * 4)
            assert orig == 136 and h == 66, f'Bad ref slot {slot} in res {idx}: {(at, orig, h)}'

    # Check opponent selectors across ALL 14 fights (and verify movies match their fight PFT3 header!)
    required_combat = {
        0: [26], 1: [26, 20, 200], 3: [26, 64], 7: [26],
        8: [62, 72, 208], 10: [26, 64], 11: [26, 62], 12: [80, 88, 90],
    }
    fight_summary = {}
    for m in range(14):
        raw = resource(cart, m)
        hdr = raw[32768:33280]
        assert hdr[:4] == b'PFT3'
        poses = struct.unpack_from('<H', hdr, 10)[0]
        assert 1 <= poses <= 48, (m, poses)
        sel = hdr[64:320]
        for a1 in required_combat.get(m, []):
            assert sel[a1] < poses, f'M{m:02d} missing required combat selector a1={a1} (got {sel[a1]})'
        # Check high/low guard pairs where distinct
        guard_pairs = {}
        if m != 4:
            for ov in (192, 194, 196):
                guard_pairs[ov] = (sel[ov], sel[ov | 1])
                assert sel[ov] < poses, (m, ov, sel[ov])
        # Verify movies r1, r2, r3 carry identical PFT3 pose count & selector table!
        for rno, midx in ((1, 82 + m), (2, 53 + m), (3, 67 + m)):
            mraw = resource(cart, midx)
            moff = 1024 if midx >= 82 else struct.unpack_from('<H', mraw, 288)[0] * 512 + 1024
            mhdr = mraw[moff + 32768:moff + 33280]
            assert mhdr[:12] == hdr[:12] and mhdr[64:320] == hdr[64:320], (
                f'Movie res {midx} (M{m:02d} r{rno}) PFT3 header disagrees with fight {m}!'
            )
        fight_summary[m] = dict(poses=poses, combat_mapped={a1: sel[a1] for a1 in required_combat.get(m, [])},
                                has_dual_guard=bool(m != 4 and sel[193] < poses and sel[193] != sel[192]))
    return fight_summary


def run_cuzebox_visual_tests(uze_path: Path, elf_path: Path, shots_dir: Path, port: int):
    shots_dir.mkdir(parents=True, exist_ok=True)
    _, s = load(elf_path)
    # Find core field offsets from nm or fixed offsets? Let's read core.mac_action, core.mac_action_timer, core.fight_graphics.a1 directly via cuzebox!
    # Check exact offsets inside PunchOutCore using a tiny helper or reading symbols:
    # Actually we can read po_mac, po_mac_x, po_pose, po_missed, po_ticks, po_opp_hi_guard, core.ram[0x53], core.ram[0xA1], core.ram[0x90], core.ram[0xB6], core.ram[0xB8]!
    # And find core.mac_action / core.mac_action_timer via avr-gdb/pahole OR check via Playable.elf DWARF?
    # Even simpler: check offsets via avr-gcc -E / python struct or read po_mac/po_mac_x right after PO_Frame -> position() -> prepare()!
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        sd = td / 'sd'
        sd.mkdir()
        shutil.copyfile(uze_path, sd / 'PUNCHOUT.UZE')
        cfg = td / 'hardware.cfg'
        cfg.write_text(
            'Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\n'
            'RenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n'
        )
        proc = subprocess.Popen(
            [CUZEBOX, '--headless', '--paused', '--unthrottled', '--api-port', str(port),
             '--config', str(cfg), str(sd / 'PUNCHOUT.UZE')],
            cwd=td, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        c = Client(port, proc)
        try:
            def u8(sym): return c.read(s[sym], 1)[0]
            def s8(sym): return struct.unpack('<b', c.read(s[sym], 1))[0]
            def u16(sym): return int.from_bytes(c.read(s[sym], 2), 'little')
            def ram8(off): return c.read(s['core'] + off, 1)[0]

            def until(sym, timeout=60):
                at = s[sym] // 2
                if (c.cmd('READ_REGS')['pc'] & 0xFFFF) == at:
                    c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {at}')
                dl = time.monotonic() + timeout
                while not c.cmd('GET_STATE')['paused']:
                    assert time.monotonic() < dl, f'Timeout waiting for {sym}'
                    time.sleep(0.002)
                assert (c.cmd('READ_REGS')['pc'] & 0xFFFF) == at, sym

            def snap(name):
                p = shots_dir / f'{name}.png'
                c.cmd('SCREENSHOT_SETTINGS PRESET RAW')
                c.cmd(f'SCREENSHOT {p}')
                return p

            def press(mask, frames=8):
                c.cmd(f'SET_INPUT 0 {mask} {frames}')
                c.run(frames)
                c.cmd('CLEAR_INPUT 0')
                c.run(4)

            def wait_scene(sc, max_steps=120):
                for _ in range(max_steps):
                    if u8('po_scene') == sc and u8('po_enabled'):
                        return
                    assert not u8('po_error'), f'po_error={u8("po_error")}'
                    c.run(10)
                raise AssertionError(f'Did not reach scene {sc}, at {u8("po_scene")}')

            def load_match(match_idx):
                c.cmd('RESET')
                until('po_ui_started')
                until('po_ui_scene_loaded')
                c.cmd('SET_INPUT 0 8 8')
                until('po_ui_scene_loaded')
                c.cmd('CLEAR_INPUT 0')
                c.run(4)
                assert u8('po_scene') == 14, f'Expected scene 14, got {u8("po_scene")}'
                for _ in range((match_idx - u8('po_opponent')) % 14):
                    press(128, frames=4)
                assert u8('po_opponent') == match_idx
                c.cmd('SET_INPUT 0 4 8')  # BTN_SELECT enters fight directly
                until('po_ui_fight_loaded')
                c.cmd('CLEAR_INPUT 0')
                assert u8('po_scene') == 0 and u8('po_opponent') == match_idx
                until('po_prepare_published')
                until('po_prepare_published')

            # === TEST 1: Glass Joe (M00) — LOW guard + Mac Dodges + Extended Hook (a1=26) ===
            load_match(0)
            m00_sel = resource(uze_path.read_bytes(), 0)[32768 + 64:32768 + 320]
            joe_low_192 = m00_sel[192]
            joe_hi_192 = m00_sel[193]
            joe_hook_26 = m00_sel[26]
            assert joe_low_192 != joe_hi_192, (joe_low_192, joe_hi_192)
            # Wait a few frames until idle 192/194/196 displays
            for _ in range(12):
                until('po_prepare_published')
                if ram8(0xA1) == 192:
                    break
            assert ram8(0xA1) == 192 and u8('po_pose') == joe_low_192, (
                f'Joe R1 start guard mismatch: a1={ram8(0xA1)} pose={u8("po_pose")} expected low={joe_low_192} (hi={joe_hi_192})'
            )
            until('sub_video_realtime')
            until('po_prepare_published')
            snap('m00_low_guard')

            # Save clean Joe checkpoint for deterministic dodge + hook tests
            core_size = 1172
            joe_ckpt = b''.join(c.read(s['core'] + i, min(128, core_size - i)) for i in range(0, core_size, 128))
            assert u16('po_missed') == 0

            # 1A: Left Dodge full 34-frame verification + screenshots!
            # NES Punch-Out $B001 D-pad debounce requires 2 identical nonzero polls to arm a press.
            # Note: at po_prepare_published on frame N, frame N is published to front buffer;
            # on the NEXT po_prepare_published (frame N+1), cuzebox has just rendered frame N to screen!
            c.write('SRAM', s['core'] & 4095, joe_ckpt)
            left_snaps = {}
            pending = None
            for step in range(48):
                if step < 3:
                    c.cmd('SET_INPUT 0 64 10')  # BTN_LEFT
                elif step == 3:
                    c.cmd('CLEAR_INPUT 0')
                until('po_prepare_published')
                if pending:
                    left_snaps[pending[0]] = snap(pending[1])
                    pending = None
                pm, px = u8('po_mac'), s8('po_mac_x')
                if pm == 25 and px == -3 and 'startup' not in left_snaps:
                    pending = ('startup', 'mac_dodge_L_startup')
                elif pm == 108 and px == -14 and 'mid' not in left_snaps:
                    pending = ('mid', 'mac_dodge_L_mid')
                elif pm == 5 and px == -19 and 'lean' not in left_snaps:
                    pending = ('lean', 'mac_dodge_L_lean')
                elif pm == 109 and px == -23 and 'peak' not in left_snaps:
                    pending = ('peak', 'mac_dodge_L_peak')
                elif pm == 0 and px == -16 and 'recover' not in left_snaps:
                    pending = ('recover', 'mac_dodge_L_recover')
            assert set(left_snaps) == {'startup', 'mid', 'lean', 'peak', 'recover'}, left_snaps

            # Clean un-interrupted Left Dodge sequence check (no extra sub_video_realtime pauses!)
            c.write('SRAM', s['core'] & 4095, joe_ckpt)
            l_trace = []
            for step in range(48):
                if step < 3: c.cmd('SET_INPUT 0 64 10')
                elif step == 3: c.cmd('CLEAR_INPUT 0')
                until('po_prepare_published')
                l_trace.append((u8('po_mac'), s8('po_mac_x'), ram8(0x53)))
            # Verify all 34 expected frames appear contiguously in l_trace!
            exp_l = [EXP_LEFT_NORMAL[mt] for mt in range(34, 0, -1)]
            obs_l = [(a, b) for a, b, _ in l_trace]
            found_l = any(obs_l[i:i + len(exp_l)] == exp_l for i in range(len(obs_l) - len(exp_l) + 1))
            assert found_l, f'Left dodge trace mismatch!\nExpected: {exp_l}\nObserved: {obs_l}'

            # 1B: Right Dodge clean 35-frame sequence + screenshots!
            c.write('SRAM', s['core'] & 4095, joe_ckpt)
            r_trace = []
            for step in range(50):
                if step < 3: c.cmd('SET_INPUT 0 128 10')  # BTN_RIGHT
                elif step == 3: c.cmd('CLEAR_INPUT 0')
                until('po_prepare_published')
                r_trace.append((u8('po_mac'), s8('po_mac_x'), ram8(0x53)))
            exp_r = [EXP_RIGHT_NORMAL[mt] for mt in range(35, 0, -1)]
            obs_r = [(a, b) for a, b, _ in r_trace]
            found_r = any(obs_r[i:i + len(exp_r)] == exp_r for i in range(len(obs_r) - len(exp_r) + 1))
            assert found_r, f'Right dodge trace mismatch!\nExpected: {exp_r}\nObserved: {obs_r}'

            # Capture Right Dodge key screenshots
            c.write('SRAM', s['core'] & 4095, joe_ckpt)
            right_snaps = {}
            pending = None
            for step in range(48):
                if step < 3: c.cmd('SET_INPUT 0 128 10')
                elif step == 3: c.cmd('CLEAR_INPUT 0')
                until('po_prepare_published')
                if pending:
                    right_snaps[pending[0]] = snap(pending[1])
                    pending = None
                pm, px = u8('po_mac'), s8('po_mac_x')
                if pm == 82 and px == 14 and 'mid' not in right_snaps:
                    pending = ('mid', 'mac_dodge_R_mid')
                elif pm == 6 and px == 19 and 'lean' not in right_snaps:
                    pending = ('lean', 'mac_dodge_R_lean')
                elif pm == 110 and px == 23 and 'peak' not in right_snaps:
                    pending = ('peak', 'mac_dodge_R_peak')
                elif pm == 111 and px == 16 and 'recover' not in right_snaps:
                    pending = ('recover', 'mac_dodge_R_recover')
            assert set(right_snaps) == {'mid', 'lean', 'peak', 'recover'}, right_snaps

            # 1C: Early-Cancel Left Dodge (press BTN_RIGHT during cancel window!)
            c.write('SRAM', s['core'] & 4095, joe_ckpt)
            lc_trace = []
            for step in range(36):
                if step < 3: c.cmd('SET_INPUT 0 64 10')
                elif step == 3: c.cmd('CLEAR_INPUT 0')
                elif 17 <= step < 20: c.cmd('SET_INPUT 0 128 10')  # BTN_RIGHT cancels Left Dodge
                elif step == 20: c.cmd('CLEAR_INPUT 0')
                until('po_prepare_published')
                lc_trace.append((u8('po_mac'), s8('po_mac_x'), ram8(0x53)))
            exp_lc = [EXP_LEFT_CANCEL[mt] for mt in range(5, 0, -1)]
            obs_lc_97 = [(a, b) for a, b, p53 in lc_trace if p53 == 97]
            assert obs_lc_97[:5] == exp_lc, f'Left early-cancel mismatch: got {obs_lc_97}, exp {exp_lc}'

            # 1D: Early-Cancel Right Dodge (press BTN_LEFT during cancel window!)
            c.write('SRAM', s['core'] & 4095, joe_ckpt)
            rc_trace = []
            for step in range(38):
                if step < 3: c.cmd('SET_INPUT 0 128 10')
                elif step == 3: c.cmd('CLEAR_INPUT 0')
                elif 17 <= step < 20: c.cmd('SET_INPUT 0 64 10')  # BTN_LEFT cancels Right Dodge
                elif step == 20: c.cmd('CLEAR_INPUT 0')
                until('po_prepare_published')
                rc_trace.append((u8('po_mac'), s8('po_mac_x'), ram8(0x53)))
            exp_rc = [EXP_RIGHT_CANCEL[mt] for mt in range(7, 0, -1)]
            obs_rc_96 = [(a, b) for a, b, p53 in rc_trace if p53 == 96]
            assert obs_rc_96[:7] == exp_rc, f'Right early-cancel mismatch: got {obs_rc_96}, exp {exp_rc}'

            # 1E: Glass Joe code 21 extended hook/uppercut (a1=24 windup -> a1=26 EXTENDED FIST!)
            raw_joe = bytearray(joe_ckpt)
            raw_joe[0x36:0x38] = bytes((1, 0))
            raw_joe[0x90:0x92] = bytes((128 | 21, 129))
            c.write('SRAM', s['core'] & 4095, raw_joe)
            saw_24 = saw_26 = False
            pending = None
            for step in range(85):
                until('po_prepare_published')
                if pending:
                    snap(pending)
                    pending = None
                    if saw_26:
                        break
                a1, pose = ram8(0xA1), u8('po_pose')
                if a1 == 24 and not saw_24:
                    saw_24 = True
                    pending = 'm00_code21_a24_windup'
                if a1 == 26 and not saw_26:
                    assert pose == joe_hook_26, f'Joe code 21 a1=26 wrong pose {pose} != {joe_hook_26}'
                    saw_26 = True
                    pending = 'm00_code21_a26_extended_fist'
            assert saw_24 and saw_26, (saw_24, saw_26)
            assert u16('po_missed') == 0

            # === TEST 2: Von Kaiser (M01) — LOW guard, HIGH guard, Jab (a1=14), Extended Uppercut (a1=26) ===
            load_match(1)
            m01_sel = resource(uze_path.read_bytes(), 1)[32768 + 64:32768 + 320]
            kai_low_192 = m01_sel[192]
            kai_hi_192 = m01_sel[193]
            kai_upct_26 = m01_sel[26]
            kai_jab_14 = m01_sel[14]
            assert kai_low_192 != kai_hi_192
            for _ in range(12):
                until('po_prepare_published')
                if ram8(0xA1) == 192:
                    break
            assert ram8(0xA1) == 192 and u8('po_pose') == kai_low_192, (
                f'Kaiser R1 start guard mismatch: pose={u8("po_pose")} != low {kai_low_192}'
            )
            until('po_prepare_published'); snap('m01_low_guard')
            kai_ckpt = b''.join(c.read(s['core'] + i, min(128, core_size - i)) for i in range(0, core_size, 128))

            # 2A: Von Kaiser code 22 (jab): verify HIGH guard at a1=192 during windup + extended jab a1=14!
            raw_k = bytearray(kai_ckpt)
            raw_k[0x36:0x38] = bytes((1, 0))
            raw_k[0x90:0x92] = bytes((128 | 22, 129))
            c.write('SRAM', s['core'] & 4095, raw_k)
            saw_hi = saw_jab = False
            pending = None
            for step in range(60):
                until('po_prepare_published')
                if pending:
                    snap(pending)
                    pending = None
                    if saw_jab:
                        break
                a1, pose = ram8(0xA1), u8('po_pose')
                if step >= 15 and a1 == 192 and not saw_hi:
                    assert pose == kai_hi_192, f'Kaiser code 22 high guard mismatch: {pose} != {kai_hi_192}'
                    saw_hi = True
                    pending = 'm01_high_guard'
                if a1 == 14 and not saw_jab:
                    assert pose == kai_jab_14
                    saw_jab = True
                    pending = 'm01_code22_a14_jab'
            assert saw_hi and saw_jab, (saw_hi, saw_jab)

            # 2B: Von Kaiser code 23 (uppercut): Mac dodges on telegraph -> Kaiser whiffs into a1=26 (NEW EXTENDED UPPERCUT FIST!)
            raw_k = bytearray(kai_ckpt)
            raw_k[0x36:0x38] = bytes((1, 0))
            raw_k[0x90:0x92] = bytes((128 | 23, 129))
            c.write('SRAM', s['core'] & 4095, raw_k)
            saw_k24 = saw_k26 = False
            k23_seq = []
            pending = None
            for step in range(90):
                if 24 <= step < 27:
                    c.cmd('SET_INPUT 0 64 10')  # Mac dodges left -> peak lean right at step 42 contact!
                elif step == 27:
                    c.cmd('CLEAR_INPUT 0')
                until('po_prepare_published')
                if pending:
                    snap(pending)
                    pending = None
                    if saw_k26:
                        break
                a1, pose = ram8(0xA1), u8('po_pose')
                if not k23_seq or k23_seq[-1] != a1:
                    k23_seq.append(a1)
                if a1 == 24 and not saw_k24:
                    saw_k24 = True
                    pending = 'm01_code23_a24_windup'
                if a1 == 26 and not saw_k26:
                    assert pose == kai_upct_26, f'Kaiser code 23 a1=26 wrong pose {pose} != {kai_upct_26}'
                    saw_k26 = True
                    pending = 'm01_code23_a26_extended_uppercut'
            c.cmd('CLEAR_INPUT 0')
            assert saw_k24 and saw_k26, (saw_k24, saw_k26, k23_seq)
            assert u16('po_missed') == 0

            # === TEST 3: Referee Count Pose Reconstruction (po_mac 55..78: 66+22=88 rows) ===
            # Trigger opponent knockdown on Von Kaiser (set opponent stamina to 1 and throw a clean hit,
            # or drive round_flow into OPPONENT_COUNT directly from kai_ckpt) and verify po_mac in 55..78 renders cleanly!
            load_match(0)
            # Knock Glass Joe down with authentic inputs or set stamina=1 so next clean jab triggers KO count
            # Wait: let's simply knock down Joe cleanly via normal punches? Even faster & 100% deterministic:
            # read core.opponent_stamina? Let's set ram[0x398]=1 (Joe stamina=1), wait for idle, punch face!
            # Actually check core.ram[0x398] (0x198 in packed ram!) and throw UP+A or B!
            joe2_ckpt = b''.join(c.read(s['core'] + i, min(128, core_size - i)) for i in range(0, core_size, 128))
            raw_kd = bytearray(joe2_ckpt)
            raw_kd[0x198] = raw_kd[0x199] = raw_kd[0x19A] = 1  # $0398..$039A opponent stamina = 1
            raw_kd[850] = 1  # core.opponent_stamina
            c.write('SRAM', s['core'] & 4095, raw_kd)
            saw_ref_count = None
            pending = None
            max_pm = 0
            for step in range(700):
                if u8('po_phase') == 0:
                    if 4 <= (step % 24) < 7:
                        c.cmd('SET_INPUT 0 17 10')  # BTN_UP | BTN_B left face punch
                    elif (step % 24) == 7:
                        c.cmd('CLEAR_INPUT 0')
                else:
                    c.cmd('CLEAR_INPUT 0')
                until('po_prepare_published')
                if pending:
                    snap(pending)
                    pending = None
                    break
                pm = u8('po_mac')
                if pm > max_pm:
                    max_pm = pm
                if 68 <= pm <= 78 and saw_ref_count is None:
                    saw_ref_count = pm
                    pending = 'm00_referee_count_88rows'
            c.cmd('CLEAR_INPUT 0')
            assert saw_ref_count is not None, f'Did not observe referee count pose (68..78), max_pm={max_pm} phase={u8("po_phase")} opp_hp={u8("po_opp_health")}'
            assert u16('po_missed') == 0

            return dict(
                left_dodge_exact=True,
                right_dodge_exact=True,
                left_cancel_exact=True,
                right_cancel_exact=True,
                joe_low_guard_pose=joe_low_192,
                joe_high_guard_pose=joe_hi_192,
                joe_hook_a26_pose=joe_hook_26,
                kaiser_low_guard_pose=kai_low_192,
                kaiser_high_guard_pose=kai_hi_192,
                kaiser_jab_a14_pose=kai_jab_14,
                kaiser_uppercut_a26_pose=kai_upct_26,
                referee_count_pose=saw_ref_count,
                po_missed=u16('po_missed'),
            )
        finally:
            c.close()
            proc.terminate()
            proc.wait(timeout=10)


def build_contact_sheet(shots_dir: Path, out_png: Path):
    order = [
        'mac_dodge_L_startup', 'mac_dodge_L_mid', 'mac_dodge_L_lean', 'mac_dodge_L_peak', 'mac_dodge_L_recover',
        'mac_dodge_R_mid', 'mac_dodge_R_lean', 'mac_dodge_R_peak', 'mac_dodge_R_recover',
        'm00_low_guard', 'm00_code21_a24_windup', 'm00_code21_a26_extended_fist',
        'm01_low_guard', 'm01_high_guard', 'm01_code22_a14_jab', 'm01_code23_a24_windup', 'm01_code23_a26_extended_uppercut',
        'm00_referee_count_88rows',
    ]
    imgs = [Image.open(shots_dir / f'{n}.png').convert('RGB') for n in order if (shots_dir / f'{n}.png').exists()]
    if not imgs:
        return
    w, h = imgs[0].size
    cols = 4
    rows = (len(imgs) + cols - 1) // cols
    sheet = Image.new('RGB', (w * cols, h * rows), (16, 16, 16))
    for i, im in enumerate(imgs):
        sheet.paste(im, ((i % cols) * w, (i // cols) * h))
    sheet.save(out_png)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--build', type=Path, default=ROOT / 'build/triplet-60fps-v8')
    p.add_argument('--shots', type=Path, default=ROOT / 'build/triplet-60fps-v8/visual_shots')
    p.add_argument('--port', type=int, default=20088)
    args = p.parse_args()
    uze = args.build / 'PUNCHOUT.UZE'
    elf = args.build / 'Playable.elf'
    cart_audit = audit_cartridge_assets(uze)
    live = run_cuzebox_visual_tests(uze, elf, args.shots, args.port)
    sheet_path = args.shots / 'v8_visual_contact_sheet.png'
    build_contact_sheet(args.shots, sheet_path)
    report = dict(passed=True, live=live, cartridge_fights=cart_audit, contact_sheet=str(sheet_path))
    (args.shots / 'visual_v8_report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, live=live, contact_sheet=str(sheet_path)), indent=2))


if __name__ == '__main__':
    main()
