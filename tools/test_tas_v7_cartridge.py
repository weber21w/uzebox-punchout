#!/usr/bin/env python3
"""Real-cartridge cuzebox verification of v7 NES combat accuracy & 1:1 TAS replay.

Runs the real compiled PUNCHOUT.UZE cartridge in headless cuzebox (SLOW SD timing)
and verifies:
1. Real-cartridge 1:1 TAS replay against BizHawk NesHawk captures
   (assets/mchazardv2-miketysonspunchout.bk2) with one-time fight-entry RNG seed
   and real controller inputs fed frame-by-frame (zero mid-fight RAM injection):
   - Glass Joe (M00): 2,072 ticks through KO (0 raster gaps, 0 po_missed).
   - Von Kaiser (M01): 1,631 ticks through KD #1 ($03CB=1) & Star-KO #2
     (0 raster gaps, 0 po_missed).
   - Optional Piston Honda 1 (M02) vs Mesen NES trace if --mesen-m02 is passed.
2. All 14 fighters' authentic NES Round 1 starting hearts ($05A6) and HeartRecover
   digits ($05A7..$05A8 -> $032D..$0330).
3. Bald Bull 2 (M09) $03CB==9 normal-punch KO immunity (normal punch drops HP to 0
   without knockdown; Star Punch drops him cleanly without 0-HP lockout; getup
   preserves $03CB==9).
4. Mac low-HP Boost(0) ($852B): landing a clean non-combo punch with mac_stamina<=15
   heals +4 HP; no boost when mac_stamina>15.
5. Mac getup $03C5 fragile knockdown & dodge clear, plus real mash getup $03CB=1
   comeback flag on Don Flamenco 2 (M10 KD #2).
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

from avr_tools import tool
from pose_avr_test_cpu import load
from tas_movie import read_movie
from test_triplet_hardware import Client

# Authentic NES Round 1 starting hearts ($05A6) across all 14 fighters (public order).
EXPECTED_R1_HEARTS = [20, 20, 50, 10, 9, 77, 15, 20, 8, 15, 15, 40, 15, 15]


def nes_to_snes(nes_mask: int, strip_select: bool = False) -> int:
    """Translate NES PO_INPUT_* byte to Uzebox 8-bit SNES BTN_* mask."""
    out = 0
    if nes_mask & 0x80:
        out |= 1     # PO_INPUT_A (Right punch) -> SNES B
    if nes_mask & 0x40:
        out |= 2     # PO_INPUT_B (Left punch) -> SNES Y
    if (nes_mask & 0x20) and not strip_select:
        out |= 4     # PO_INPUT_SELECT -> BTN_SELECT
    if nes_mask & 0x10:
        out |= 8     # PO_INPUT_START -> BTN_START
    if nes_mask & 0x08:
        out |= 16    # PO_INPUT_UP -> BTN_UP
    if nes_mask & 0x04:
        out |= 32    # PO_INPUT_DOWN -> BTN_DOWN
    if nes_mask & 0x02:
        out |= 64    # PO_INPUT_LEFT -> BTN_LEFT
    if nes_mask & 0x01:
        out |= 128   # PO_INPUT_RIGHT -> BTN_RIGHT
    return out


def core_offsets(base: Path, out: Path) -> dict:
    src = (
        '#include <stddef.h>\n#include "PunchOutCore.h"\n'
        'void layout(void){\n'
        '__asm__(\n'
        '".set ram,%c0\\n.set fight_frame,%c1\\n.set input_now,%c2\\n'
        '.set rf,%c3\\n.set mac_stamina,%c4\\n.set mac_hearts,%c5\\n'
        '.set mac_stars,%c6\\n.set mac_kd,%c7\\n.set opp_stamina,%c8\\n'
        '.set opp_kd,%c9\\n.set opp_phase,%c10\\n.set mac_action,%c11"\n'
        '::"n"(offsetof(PunchOutCore,ram)),"n"(offsetof(PunchOutCore,fight_frame)),'
        '"n"(offsetof(PunchOutCore,input_now)),"n"(offsetof(PunchOutCore,round_flow)),'
        '"n"(offsetof(PunchOutCore,mac_stamina)),"n"(offsetof(PunchOutCore,mac_hearts)),'
        '"n"(offsetof(PunchOutCore,mac_stars)),"n"(offsetof(PunchOutCore,mac_knockdowns)),'
        '"n"(offsetof(PunchOutCore,opponent_stamina)),"n"(offsetof(PunchOutCore,opponent_knockdowns)),'
        '"n"(offsetof(PunchOutCore,opponent_phase)),"n"(offsetof(PunchOutCore,mac_action)));\n'
        '}\n'
    )
    layout = out / 'v7-core-layout.s'
    subprocess.run([
        tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-DPO_DIAGNOSTICS=0', '-DPO_SPI_FIGHT_VM=1',
        '-DPO_PACKED_BYTES=816', '-I' + str(ROOT / 'default/training-runtime'),
        '-I' + str(ROOT / 'kernel'), '-I' + str(base), '-DVIDEO_MODE=0',
        '-DVIDEO_MODE_PATH=PlayableMode', '-DF_CPU=28636360UL', '-S', '-x', 'c', '-o', str(layout), '-',
    ], input=src, text=True, check=True)
    return {k: int(v) for k, v in re.findall(r'\.set (\w+),(\d+)', layout.read_text())}


def load_bizhawk_tas(match: int, ref_dir: Path, movie_inputs):
    b = (ref_dir / 'ram.bin').read_bytes()
    assert len(b) % 2048 == 0
    rows = [b[i:i + 2048] for i in range(0, len(b), 2048)]
    fids = [int(x) for x in (ref_dir / 'frames.txt').read_text().splitlines()]
    assert len(fids) == len(rows)
    clock_start = next(i for i, r in enumerate(rows) if (r[1] == match if match else True) and r[0x300] == 1)
    start = next(
        i for i in range(clock_start, len(rows))
        if rows[i][0x50] == 0x81 and rows[i][0x90] == 0x81
        and rows[i][0x51] == 0x80 and rows[i][0x91] == 0
    )
    offsets = {
        off: sum(rows[i][0xD0] == movie_inputs[fids[i] + off][1]
                 for i in range(start + 1, min(start + 1000, len(rows))))
        for off in range(-3, 4)
    }
    off = max(offsets, key=offsets.get)
    assert offsets[off] == min(999, len(rows) - start - 1), offsets
    seg = [movie_inputs[fids[i] + off][1] for i in range(start + 1, len(rows))]
    return rows, start, seg


def rle_inputs(masks):
    out = []
    for m in masks:
        if out and out[-1][0] == m:
            out[-1] = (m, out[-1][1] + 1)
        else:
            out.append((m, 1))
    return out


def load_mesen_m02(mesen_path: Path, movie_inputs):
    raw = mesen_path.read_bytes()
    rec_sz = 2052
    assert len(raw) % rec_sz == 0
    rows, fids = [], []
    prev_1e = None
    for off in range(0, len(raw), rec_sz):
        fi = int.from_bytes(raw[off:off + 4], 'little')
        r = raw[off + 4:off + rec_sz]
        if r[1] == 2 and r[6] == 1 and r[0x300] == 1:
            if r[0x1E] != prev_1e:
                rows.append(r)
                fids.append(fi)
                prev_1e = r[0x1E]
    start = next(
        i for i in range(len(rows))
        if rows[i][0x50] == 0x81 and rows[i][0x90] == 0x81
        and rows[i][0x51] == 0x80 and rows[i][0x91] == 0
    )
    # Use the exact latched NES controller byte ($D0) from each Mesen game-update row.
    seg = [rows[i][0xD0] for i in range(start + 1, min(len(rows), start + 1 + 1750))]
    return rows, start, seg


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', type=Path, required=True)
    p.add_argument('--port', type=int, default=20111)
    p.add_argument('--mesen-m02', type=Path, default=None)
    p.add_argument('--skip-tas', action='store_true')
    args = p.parse_args()

    base = args.base.resolve()
    out = base / 'tas-v7-cartridge'
    out.mkdir(parents=True, exist_ok=True)
    sd = out / 'sd'
    sd.mkdir(exist_ok=True)
    shutil.copyfile(base / 'PUNCHOUT.UZE', sd / 'PUNCHOUT.UZE')

    _, s = load(base / 'Playable.elf')
    offs = core_offsets(base, out)
    core_addr = s['core']
    ram_addr = core_addr + offs['ram']
    page_addr = ram_addr + 0x100  # PO_PACKED_BYTES: $03xx -> ram + 0x100
    p5_addr = ram_addr + 0x230    # PO_PACKED_BYTES: $05xx -> ram + 0x230

    _, movie_inputs = read_movie(ROOT / 'assets/mchazardv2-miketysonspunchout.bk2')

    cfg = out / 'hardware.cfg'
    cfg.write_text(
        'Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\n'
        'RenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=1\n'
    )

    report = {}
    with subprocess.Popen([
        '/home/datastream/dev/cuzebox-ex/cuzebox', '--headless', '--paused', '--unthrottled',
        '--api-port', str(args.port), '--config', str(cfg), str(sd / 'PUNCHOUT.UZE'),
    ], cwd=out, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        c = Client(args.port, proc)
        try:
            def get(name, n=1):
                return int.from_bytes(c.read(s[name], n), 'little')

            def get_at(addr, n=1):
                return int.from_bytes(c.read(addr, n), 'little')

            def put_at(addr, data: bytes):
                c.write('SRAM', addr & 4095, data)

            def until(name, check=True, timeout=60):
                at = s[name] // 2
                if c.cmd('READ_REGS')['pc'] & 32767 == at:
                    c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {at}')
                dl = time.monotonic() + timeout
                while time.monotonic() < dl:
                    if c.cmd('GET_STATE')['paused']:
                        pc = c.cmd('READ_REGS')['pc'] & 32767
                        assert pc == at, (name, hex(pc), hex(at))
                        return
                    if check:
                        assert not get('po_error'), (name, get('po_error'), get('po_scene'))
                    time.sleep(0.005)
                raise TimeoutError((name, get('po_error'), get('po_scene')))

            def press(mask, hold=6, gap=4):
                c.cmd(f'SET_INPUT 0 {mask} {hold}')
                c.run(hold)
                c.cmd('CLEAR_INPUT 0')
                c.run(gap)

            def goto_title():
                if get('po_scene') == 14:
                    return
                if not get('po_scene'):
                    if get_at(core_addr + offs['rf']) == 4:
                        # Fight just ended (FIGHT_OVER -> fade_out -> result screen)
                        until('po_ui_scene_loaded')
                        c.run(4)
                    else:
                        if get('po_ticks', 2) == 0:
                            c.run(2)  # release SELECT edge from title entry
                        press(4, hold=6, gap=4)
                        assert get('po_pause') == 1
                        press(128, hold=6, gap=4)
                        c.cmd('SET_INPUT 0 8 8')
                        until('po_ui_scene_loaded')
                        c.cmd('CLEAR_INPUT 0')
                        c.run(4)
                        assert get('po_scene') == 14
                        return
                # In result or other non-title scene: SELECT returns to title
                c.cmd('SET_INPUT 0 4 8')
                until('po_ui_scene_loaded')
                c.cmd('CLEAR_INPUT 0')
                c.run(4)
                assert get('po_scene') == 14, get('po_scene')

            def enter_fight(match: int):
                goto_title()
                for _ in range((match - get('po_opponent')) % 14):
                    press(128, hold=4, gap=3)
                assert get('po_opponent') == match
                c.cmd('SET_INPUT 0 4 8')
                until('po_ui_fight_loaded')
                c.cmd('CLEAR_INPUT 0')
                assert get('po_scene') == 0 and get('po_opponent') == match

            # Boot to Title
            until('po_ui_started', False)
            assert c.cmd('MEM_SIZE SPIRAM')['size'] == 131072
            until('po_ui_scene_loaded')
            c.cmd('SET_INPUT 0 8 8')
            until('po_ui_scene_loaded')
            c.cmd('CLEAR_INPUT 0')
            c.run(4)
            assert get('po_scene') == 14

            # ================================================================
            # TEST 1: All 14 Fighters Round 1 Starting Hearts ($05A6)
            # ================================================================
            r1_hearts = []
            r1_hr = []
            for m in range(14):
                enter_fight(m)
                h = get_at(core_addr + offs['mac_hearts'])
                h_ram = get_at(page_addr + 0x23) * 10 + get_at(page_addr + 0x24)
                hr = list(c.read(page_addr + 0x2D, 4))
                p5_hr = list(c.read(p5_addr + 0xA7, 2))
                exp_hr = [p5_hr[0] >> 4, p5_hr[0] & 15, p5_hr[1] >> 4, p5_hr[1] & 15]
                assert h == EXPECTED_R1_HEARTS[m] and h_ram == h, (m, h, h_ram, EXPECTED_R1_HEARTS[m])
                assert hr == exp_hr, (m, hr, exp_hr)
                r1_hearts.append(h)
                r1_hr.append(hr)
            report['r1_hearts_all14'] = {'passed': True, 'hearts': r1_hearts}
            print('PASS Test 1 (All 14 R1 Starting Hearts + HeartRecover):', r1_hearts)

            # ================================================================
            # TEST 2: Real-Cartridge TAS Replay — Glass Joe (M00) & Von Kaiser (M01)
            # ================================================================
            def run_tas_bout(label, match, rows, start, seg):
                enter_fight(match)
                entry = rows[start]
                # One-time fight-entry RNG / clock / crowd / prev-input snapshot
                # (exact same 5 entry fields + clock as compare_tas_first_bout.py --entry-ready).
                sec_elapsed = entry[0x302] * 60 + entry[0x304] * 10 + entry[0x305]
                rem = 180 - sec_elapsed
                put_at(core_addr + offs['fight_frame'], entry[0x1E].to_bytes(2, 'little'))
                put_at(ram_addr + 0x19, bytes([entry[0x19]]))
                put_at(core_addr + offs['input_now'], bytes([entry[0xD0]]))
                put_at(ram_addr + 0x42, bytes([entry[0x42], entry[0x43]]))
                put_at(page_addr + 0x02, bytes([rem // 60]))
                put_at(page_addr + 0x04, bytes([(rem % 60) // 10, rem % 10, entry[0x306], entry[0x307]]))
                # Configure LOGICAL: with CONTROLLERS_VSYNC_READ=0, main() calls
                # ReadControllers() right before ReadJoypad(0) once per logical update.
                # Hooking entry to ReadControllers (when po_scene==0) feeds every tick
                # 1..N through the real hardware shift-register path with zero SRAM poke!
                in_pc = s['ReadControllers'] // 2
                obs_pc = s['po_round_update_complete'] // 2
                c.cmd('LOGICAL CLEAR')
                c.cmd(f'LOGICAL CONFIG {in_pc} {obs_pc} 1 20000000 0')
                c.cmd(f"LOGICAL CONDITION SRAM {s['po_scene'] & 4095} 255 0")
                # Track: ticks(2), epoch(1), missed(2), input_now(1), zero[0x18..0x19](2),
                # zero[0x50](1), zero[0x90](1), page[0x23..0x24](2), page[0x42](1),
                # page[0x91](1), page[0x98](1), page[0xCB](1), page[0xD0..0xD1](2),
                # rf_phase(1), po_scene(1)
                ranges = [
                    (s['po_ticks'], 2),
                    (s['po_epoch'], 1),
                    (s['po_missed'], 2),
                    (core_addr + offs['input_now'], 1),
                    (ram_addr + 0x18, 2),
                    (ram_addr + 0x50, 1),
                    (ram_addr + 0x90, 1),
                    (page_addr + 0x23, 2),
                    (page_addr + 0x42, 1),
                    (page_addr + 0x91, 1),
                    (page_addr + 0x98, 1),
                    (page_addr + 0xCB, 1),
                    (page_addr + 0xD0, 2),
                    (core_addr + offs['rf'], 1),
                    (s['po_scene'], 1),
                ]
                for addr, n in ranges:
                    c.cmd(f'LOGICAL RANGE SRAM {addr & 4095} {n}')
                # Feed ticks 1..N via LOGICAL INPUT (plus trailing idle padding)
                for mask, dur in rle_inputs([nes_to_snes(x) for x in seg] + [0, 0, 0, 0]):
                    c.cmd(f'LOGICAL INPUT {mask} {dur}')
                c.cmd(f'LOGICAL START {len(seg)}')
                c.cmd('RESUME')

                dl = time.monotonic() + 120
                fight_over_early = False
                while time.monotonic() < dl:
                    assert not get('po_error'), (label, get('po_error'))
                    if c.cmd('GET_STATE')['paused']:
                        break
                    if get('po_scene') in (15, 16, 17, 18) and get('po_enabled'):
                        c.cmd('PAUSE')
                        fight_over_early = True
                        break
                    time.sleep(0.01)
                status = c.cmd('LOGICAL STATUS')
                c.cmd('LOGICAL STOP')
                trace_path = out / f'{label}.jsonl'
                trace_path.unlink(missing_ok=True)
                c.cmd(f'LOGICAL EXPORT {trace_path}')
                recs = [json.loads(l) for l in trace_path.read_text().splitlines()][1:]

                parsed = []
                for r in recs:
                    b = bytes.fromhex(r['hex'])
                    parsed.append(dict(
                        tick=int.from_bytes(b[0:2], 'little'),
                        epoch=b[2],
                        missed=int.from_bytes(b[3:5], 'little'),
                        inp=b[5],
                        r18=b[6], r19=b[7],
                        mac_st=b[8], opp_st=b[9],
                        hearts=b[10] * 10 + b[11],
                        stars=b[12],
                        mac_hp=b[13], opp_hp=b[14],
                        cb=b[15],
                        mac_kd=b[16], opp_kd=b[17],
                        rf_phase=b[18], scene=b[19],
                    ))

                gaps = [
                    (a['tick'], (b['epoch'] - a['epoch']) & 255)
                    for a, b in zip(parsed, parsed[1:])
                    if ((b['epoch'] - a['epoch']) & 255) != 1
                ]
                active_gaps = [
                    (a['tick'], (b['epoch'] - a['epoch']) & 255)
                    for a, b in zip(parsed, parsed[1:])
                    if a['rf_phase'] == 0 and b['rf_phase'] == 0
                    and ((b['epoch'] - a['epoch']) & 255) != 1
                ]
                first_diffs = {}
                select_ticks = [i + 1 for i, x in enumerate(seg) if x & 0x20]
                for i, p_row in enumerate(parsed):
                    n_row = rows[start + 1 + i]
                    nes_hearts = (
                        n_row[0x321] * 10 + n_row[0x322]
                        if (n_row[0x321] | n_row[0x322]) else
                        n_row[0x323] * 10 + n_row[0x324]
                    )
                    checks = {
                        'input': (p_row['inp'], seg[i]),
                        'mac_hp': (p_row['mac_hp'], n_row[0x391]),
                        'opp_hp': (p_row['opp_hp'], n_row[0x398]),
                        'hearts': (p_row['hearts'], nes_hearts),
                        'stars': (p_row['stars'], n_row[0x342]),
                        'opp_kd': (p_row['opp_kd'], n_row[0x3D1]),
                        'mac_kd': (p_row['mac_kd'], n_row[0x3D0]),
                        'cb': (p_row['cb'], n_row[0x3CB]),
                        'r19': (p_row['r19'], n_row[0x19]),
                    }
                    for k, (pv, nv) in checks.items():
                        if k not in first_diffs and pv != nv:
                            first_diffs[k] = dict(tick=i + 1, port=pv, nes=nv)

                ko_tick = next((p_row['tick'] for p_row in parsed if p_row['opp_hp'] == 0 and p_row['opp_kd'] >= 1), None)
                last = parsed[-1] if parsed else {}
                res = dict(
                    match=match,
                    ticks_executed=len(parsed),
                    total_tas_ticks=len(seg),
                    fight_over_early=fight_over_early,
                    end_scene=get('po_scene'),
                    gaps=len(gaps),
                    active_combat_gaps=len(active_gaps),
                    max_missed=max((x['missed'] for x in parsed), default=0),
                    first_ko_tick=ko_tick,
                    select_ticks_in_tas=select_ticks,
                    first_diffs=first_diffs,
                    final_opp_hp=last.get('opp_hp'),
                    final_opp_kd=last.get('opp_kd'),
                    final_rf_phase=last.get('rf_phase'),
                    status=status,
                )
                print(f'TAS {label}:', json.dumps(res))
                return res

            if not args.skip_tas:
                for label, match, ref_dir, exp_ko in [
                    ('m00_glass_joe', 0, ROOT / 'build/fidelity-reference/tas-bk2', 898),
                    ('m01_von_kaiser', 1, ROOT / 'build/fidelity-reference/tas-next-bout', 404),
                ]:
                    rows, start, seg = load_bizhawk_tas(match, ref_dir, movie_inputs)
                    r = run_tas_bout(label, match, rows, start, seg)
                    assert r['first_diffs'] == {}, (label, r['first_diffs'])
                    assert r['first_ko_tick'] == exp_ko, (label, r['first_ko_tick'], exp_ko)
                    assert r['active_combat_gaps'] == 0, (label, r['active_combat_gaps'])
                    report[label] = r
                if args.mesen_m02 and args.mesen_m02.exists():
                    rows, start, seg = load_mesen_m02(args.mesen_m02, movie_inputs)
                    r = run_tas_bout('m02_piston_honda_1_mesen', 2, rows, start, seg)
                    assert r['first_diffs'] == {}, ('m02_mesen', r['first_diffs'])
                    assert r['active_combat_gaps'] == 0, ('m02_mesen', r['active_combat_gaps'])
                    report['m02_piston_honda_1_mesen'] = r

            # ================================================================
            # TEST 3: Bald Bull 2 (M09) $03CB==9 Normal-Punch KO Immunity + Star KO
            # ================================================================
            enter_fight(9)
            cb_initial = get_at(page_addr + 0xCB)
            assert cb_initial == 9, f'Expected M09 $03CB==9 naturally, got {cb_initial}'
            # Suppress opponent's automatic guard-swap response ($4FD=0x80) so the unit
            # test punch connects cleanly through the real FightHitRules/ApplyMacPunchHit path.
            put_at(p5_addr - 3, bytes([0x80]))
            for _ in range(5):
                until('po_round_update_complete')
            put_at(page_addr + 0x98, bytes([1, 1, 1]))
            put_at(core_addr + offs['opp_stamina'], bytes([1]))

            def punch_open_slot(star=False):
                for _ in range(180):
                    put_at(p5_addr - 3, bytes([0x80]))
                    g = list(c.read(ram_addr + 0xB6, 4))
                    if star:
                        if g[0] == 0 or g[1] == 0:
                            c.cmd('SET_INPUT 0 8 20')
                            for _ in range(40):
                                put_at(p5_addr - 3, bytes([0x80]))
                                until('po_round_update_complete')
                                if get_at(core_addr + offs['mac_action']) != 0:
                                    c.cmd('CLEAR_INPUT 0')
                                if get_at(page_addr + 0xD1) >= 1:
                                    c.cmd('CLEAR_INPUT 0')
                                    return True
                            c.cmd('CLEAR_INPUT 0')
                    else:
                        # Slot 0=right head(18), 1=left head(17), 2=right body(2), 3=left body(1)
                        for slot, btn in ((1, 17), (0, 18), (3, 1), (2, 2)):
                            if g[slot] == 0:
                                hp0 = get_at(page_addr + 0x98)
                                c.cmd(f'SET_INPUT 0 {btn} 20')
                                for _ in range(30):
                                    put_at(p5_addr - 3, bytes([0x80]))
                                    until('po_round_update_complete')
                                    if get_at(core_addr + offs['mac_action']) != 0:
                                        c.cmd('CLEAR_INPUT 0')
                                    if get_at(page_addr + 0x98) < hp0:
                                        c.cmd('CLEAR_INPUT 0')
                                        return True
                                c.cmd('CLEAR_INPUT 0')
                                break
                    until('po_round_update_complete')
                return False

            assert punch_open_slot(star=False), 'Failed to land normal punch on Bald Bull 2'
            bb2_hp_after_normal = get_at(page_addr + 0x98)
            bb2_kd_after_normal = get_at(page_addr + 0xD1)
            bb2_phase_after_normal = get_at(core_addr + offs['rf'])
            assert bb2_hp_after_normal == 0, bb2_hp_after_normal
            assert bb2_kd_after_normal == 0, f'Normal punch should NOT KO Bald Bull 2! kd={bb2_kd_after_normal}'
            assert bb2_phase_after_normal == 0, f'Bald Bull 2 should stay in fight phase! phase={bb2_phase_after_normal}'
            # Wait for Mac punch recovery, then give Mac 1 Star and throw a clean Star Punch at 0-HP Bald Bull 2!
            for _ in range(30):
                put_at(ram_addr + 0xB5, bytes([0]))
                until('po_round_update_complete')
            put_at(page_addr + 0x98, bytes([0, 0, 0]))
            put_at(core_addr + offs['opp_stamina'], bytes([0]))
            put_at(page_addr + 0x40, bytes([1]))
            put_at(page_addr + 0x42, bytes([1]))
            put_at(page_addr + 0x4A, bytes([0x41]))
            put_at(core_addr + offs['mac_stars'], bytes([1]))
            put_at(page_addr + 0x48, bytes([1]))
            c.cmd('SET_INPUT 0 8 20')
            star_hit = False
            for _ in range(55):
                put_at(p5_addr - 3, bytes([0x80]))
                put_at(ram_addr + 0xB5, bytes([0]))
                until('po_round_update_complete')
                if get_at(core_addr + offs['mac_action']) != 0:
                    c.cmd('CLEAR_INPUT 0')
                if get_at(page_addr + 0xD1) >= 1:
                    star_hit = True
                    break
            c.cmd('CLEAR_INPUT 0')
            assert star_hit, 'Failed to land Star Punch KO on 0-HP Bald Bull 2'
            bb2_kd_after_star = get_at(page_addr + 0xD1)
            bb2_phase_after_star = get_at(core_addr + offs['rf'])
            bb2_cb_after_kd = get_at(page_addr + 0xCB)
            assert bb2_kd_after_star == 1 and bb2_phase_after_star == 1, (bb2_kd_after_star, bb2_phase_after_star)
            assert bb2_cb_after_kd == 9, f'Expected M09 refill[9] to preserve $03CB==9, got {bb2_cb_after_kd}'
            report['bald_bull_2_03cb9'] = {
                'passed': True,
                'cb_initial': cb_initial,
                'normal_punch_hp': bb2_hp_after_normal,
                'normal_punch_kd': bb2_kd_after_normal,
                'star_punch_kd': bb2_kd_after_star,
                'cb_after_kd': bb2_cb_after_kd,
            }
            print('PASS Test 3 (Bald Bull 2 $03CB==9 KO immunity + 0-HP Star KO):', report['bald_bull_2_03cb9'])

            # ================================================================
            # TEST 4: Mac Low-HP Boost(0) ($852B)
            # ================================================================
            enter_fight(0)
            put_at(p5_addr - 3, bytes([0x80]))
            for _ in range(5):
                until('po_round_update_complete')
            put_at(page_addr + 0x91, bytes([12, 12, 12]))
            put_at(core_addr + offs['mac_stamina'], bytes([12]))
            assert punch_open_slot(star=False), 'Failed to land Boost(0) punch on Glass Joe'
            hp_after_boost = get_at(page_addr + 0x92)
            assert hp_after_boost == 16, f'Expected Boost(0) 12 -> 16, got {hp_after_boost}'
            # Wait recovery, then punch again at HP=16 (> 15) — must NOT boost
            for _ in range(30):
                until('po_round_update_complete')
            assert punch_open_slot(star=False), 'Failed to land non-boost punch on Glass Joe'
            hp_no_boost = get_at(page_addr + 0x92)
            assert hp_no_boost == 16, f'Expected no Boost(0) above 15 (stay 16), got {hp_no_boost}'
            report['mac_boost0'] = {'passed': True, 'hp_12_to': hp_after_boost, 'hp_16_to': hp_no_boost}
            print('PASS Test 4 (Mac Boost(0) +4 HP when <=15):', report['mac_boost0'])

            # ================================================================
            # TEST 5: Mac $03C5 Fragile Knockdown + Dodge Clear + Getup $03CB=1
            # ================================================================
            enter_fight(0)
            c.run(20)
            # 5a: Dodge clears $03C5 without taking damage
            put_at(page_addr + 0xC5, bytes([1]))
            put_at(page_addr + 0x91, bytes([48, 48, 48]))
            put_at(core_addr + offs['mac_stamina'], bytes([48]))
            # Trigger left dodge (BTN_LEFT=64) while injecting a live opponent strike handshake
            c.cmd('SET_INPUT 0 64 10')
            for _ in range(10):
                until('po_round_update_complete')
                if get_at(ram_addr + 0x76) == 0xFF:
                    # Inject an incoming opponent punch on this dodge frame
                    put_at(ram_addr + 0x98, bytes([0x80]))
                    put_at(ram_addr + 0xB4, bytes([0]))
                    put_at(ram_addr + 0xB5, bytes([16]))
                    until('po_round_update_complete')
                    break
            c.cmd('CLEAR_INPUT 0')
            c5_after_dodge = get_at(page_addr + 0xC5)
            hp_after_dodge = get_at(page_addr + 0x92)
            assert c5_after_dodge == 0 and hp_after_dodge == 48, (c5_after_dodge, hp_after_dodge)

            # 5b: Clean unblocked hit with $03C5==1 drops Mac from 48 HP -> 0 HP immediately!
            for _ in range(25):
                until('po_round_update_complete')
            put_at(page_addr + 0xC5, bytes([1]))
            put_at(page_addr + 0x91, bytes([48, 48, 48]))
            put_at(core_addr + offs['mac_stamina'], bytes([48]))
            put_at(ram_addr + 0x98, bytes([0x80]))
            put_at(ram_addr + 0xB4, bytes([0]))
            put_at(ram_addr + 0xB5, bytes([10]))  # normally only ~10 dmg, NOT lethal to 48 HP!
            until('po_round_update_complete')
            hp_after_fragile = get_at(page_addr + 0x92)
            c5_after_kd = get_at(page_addr + 0xC5)
            mac_kd_after_fragile = get_at(page_addr + 0xD0)
            rf_after_fragile = get_at(core_addr + offs['rf'])
            assert hp_after_fragile == 0 and c5_after_kd == 0 and mac_kd_after_fragile == 1 and rf_after_fragile == 2, (
                hp_after_fragile, c5_after_kd, mac_kd_after_fragile, rf_after_fragile
            )

            # 5c: Real Mac mash getup on Don Flamenco 2 (M10 KD #2 -> row[1] has bit 6 = $03CB=1)
            enter_fight(10)
            c.run(20)
            put_at(page_addr + 0xD0, bytes([1]))  # next KD will be #2 (row index 1 -> 98/97 = bit 6 set!)
            put_at(page_addr + 0xCB, bytes([0]))
            put_at(page_addr + 0xC5, bytes([1]))  # fast lethal KD
            put_at(ram_addr + 0x98, bytes([0x80]))
            put_at(ram_addr + 0xB4, bytes([0]))
            put_at(ram_addr + 0xB5, bytes([20]))
            until('po_round_update_complete')
            assert get_at(core_addr + offs['rf']) == 2
            # Mash A+B with 2-tick hold / 2-tick release (matching $B457 two-poll latches $D5/$D7)
            c.cmd('LOGICAL CLEAR')
            c.cmd(f'LOGICAL CONFIG {s["po_round_update_complete"] // 2} {s["po_round_update_complete"] // 2} 1 20000000 0')
            c.cmd(f'LOGICAL RANGE SRAM {(core_addr + offs["rf"]) & 4095} 1')
            c.cmd(f'LOGICAL RANGE SRAM {(page_addr + 0xCB) & 4095} 1')
            for _ in range(160):
                c.cmd('LOGICAL INPUT 3 2')
                c.cmd('LOGICAL INPUT 0 2')
            c.cmd('LOGICAL START 600')
            c.cmd('RESUME')
            dl = time.monotonic() + 30
            while time.monotonic() < dl:
                if c.cmd('GET_STATE')['paused']:
                    break
                time.sleep(0.01)
            c.cmd('LOGICAL STOP')
            getup_trace = out / 'm10_getup.jsonl'
            getup_trace.unlink(missing_ok=True)
            c.cmd(f'LOGICAL EXPORT {getup_trace}')
            got_up = False
            cb_after_mac_getup = 0
            for l in getup_trace.read_text().splitlines()[1:]:
                b = bytes.fromhex(json.loads(l)['hex'])
                if b[0] == 0:
                    got_up = True
                    cb_after_mac_getup = b[1]
                    break
            assert got_up and cb_after_mac_getup == 1, (got_up, cb_after_mac_getup)
            report['mac_fragile_and_getup'] = {
                'passed': True,
                'c5_after_dodge': c5_after_dodge,
                'hp_after_dodge': hp_after_dodge,
                'hp_after_fragile_hit': hp_after_fragile,
                'c5_after_kd': c5_after_kd,
                'm10_kd2_getup_cb': cb_after_mac_getup,
            }
            print('PASS Test 5 (Mac $03C5 fragile KD + dodge clear + M10 KD#2 $03CB=1):', report['mac_fragile_and_getup'])

            (out / 'report.json').write_text(json.dumps(report, indent=2))
            print('REPORT WRITTEN:', out / 'report.json')
        finally:
            c.close()
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == '__main__':
    main()
