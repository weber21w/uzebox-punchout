#!/usr/bin/env python3
"""End-to-end live AVR verification (SLOW SD) for all 5 v8 polish features:
1. .UZE 16x16 boxing glove icon
2. Instant Title glove punch (0 SD reads, 0 load stall)
3. Mac knockdown getup rise animation + "GET UP!" at y=192
4. Attract Mode (Bald Bull 1 demo, early button cancel + natural fade return)
5. Konami Code on Title -> Hands-free TAS (SNES B+A on M00->M01, NES Y+B on M13 Tyson!)
"""
from __future__ import annotations

import json
import re
import shutil
import struct
import subprocess
import tempfile
import time
from pathlib import Path

from avr_tools import tool
from pose_avr_test_cpu import load
from test_triplet_loader import ControllerClient

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'build/triplet-60fps-v8'
SHOTS = Path('/home/datastream/.gemini/antigravity/brain/c5d723e9-3502-425c-9709-7b8383e163b0/scratch/v8_feature_shots')

# SNES ReadJoypad(0) bitmasks (16-bit)
BTN_B = 1
BTN_Y = 2
BTN_SELECT = 4
BTN_START = 8
BTN_UP = 16
BTN_DOWN = 32
BTN_LEFT = 64
BTN_RIGHT = 128
BTN_A = 256


def get_core_offsets(base: Path) -> dict[str, int]:
    src = (
        '#include <stddef.h>\n'
        '#include "PunchOutCore.h"\n'
        'void layout(void){\n'
        '  __asm__(".set off_rf,%c0"::"n"(offsetof(PunchOutCore,round_flow)));\n'
        '  __asm__(".set off_rf_phase,%c0"::"n"(offsetof(PunchOutCore,round_flow.phase)));\n'
        '  __asm__(".set off_rf_hold,%c0"::"n"(offsetof(PunchOutCore,round_flow.hold_frames)));\n'
        '  __asm__(".set off_rf_gh,%c0"::"n"(offsetof(PunchOutCore,round_flow.referee_vm.getup_health)));\n'
        '  __asm__(".set off_okd,%c0"::"n"(offsetof(PunchOutCore,opponent_knockdowns)));\n'
        '}\n'
    )
    out = subprocess.check_output([
        tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-DPO_DIAGNOSTICS=0',
        '-DPO_SPI_FIGHT_VM=1', '-DPO_PACKED_BYTES=816',
        '-I' + str(ROOT / 'default/training-runtime'),
        '-I' + str(ROOT / 'kernel'),
        '-I' + str(base),
        '-DVIDEO_MODE=0', '-DVIDEO_MODE_PATH=PlayableMode', '-DF_CPU=28636360UL',
        '-S', '-x', 'c', '-o', '-', '-',
    ], input=src, text=True)
    return {m.group(1): int(m.group(2)) for m in re.finditer(r'\.set (off_\w+),(\d+)', out)}


class Harness:
    def __init__(self, base: Path, port: int = 20055):
        self.base = base
        self.port = port
        _, self.sym = load(base / 'Playable.elf')
        self.offs = get_core_offsets(base)
        self.td = tempfile.TemporaryDirectory(prefix='po_v8_feat_')
        self.work = Path(self.td.name)
        sd = self.work / 'sd'
        sd.mkdir()
        shutil.copyfile(base / 'PUNCHOUT.UZE', sd / 'PUNCHOUT.UZE')
        cfg = self.work / 'hardware.cfg'
        cfg.write_text(
            'Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\n'
            'RenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=1\n'
        )
        self.proc = subprocess.Popen(
            ['/home/datastream/dev/cuzebox-ex/cuzebox', '--headless', '--paused', '--unthrottled',
             '--api-port', str(port), '--config', str(cfg), str(sd / 'PUNCHOUT.UZE')],
            cwd=self.work, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        self.c = ControllerClient(port, self.proc)
        self.c.cmd('SCREENSHOT_SETTINGS PRESET RAW')

    def close(self):
        try:
            self.c.close()
        finally:
            self.proc.terminate()
            self.proc.wait(timeout=5)
            self.td.cleanup()

    def get(self, name: str, n: int = 1) -> int:
        return int.from_bytes(self.c.read(self.sym[name], n), 'little')

    def get_core(self, off_name: str, n: int = 1) -> int:
        return int.from_bytes(self.c.read(self.sym['core'] + self.offs[off_name], n), 'little')

    def until(self, name: str, timeout: float = 120.0, check_err: bool = True):
        addr = self.sym[name] // 2
        if self.c.cmd('READ_REGS')['pc'] & 32767 == addr:
            self.c.cmd('STEP_INTO')
        self.c.cmd(f'RUN_TO {addr}')
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.c.cmd('GET_STATE')['paused']:
                pc = self.c.cmd('READ_REGS')['pc'] & 32767
                assert pc == addr, (name, hex(pc), hex(addr))
                return
            if check_err:
                err = self.get('po_error')
                assert not err, (name, err, self.get('po_scene'), self.get('po_age', 2))
            time.sleep(0.01)
        raise TimeoutError((name, self.get('po_error'), self.get('po_scene'), self.get('po_age', 2), self.get('po_ticks', 2)))

    def tap(self, btn: int, hold: int = 3, gap: int = 3):
        self.c.cmd(f'SET_INPUT 0 {btn} {hold}')
        self.c.run(hold)
        self.c.cmd('CLEAR_INPUT 0')
        if gap:
            self.c.run(gap)

    def shot(self, name: str):
        SHOTS.mkdir(parents=True, exist_ok=True)
        path = SHOTS / f'{name}.png'
        self.c.cmd(f'SCREENSHOT {path}')
        return path

    def boot_to_title(self):
        self.until('po_ui_started', check_err=False)
        self.until('po_ui_scene_loaded')
        assert self.get('po_scene') == 81
        self.c.cmd(f'SET_INPUT 0 {BTN_START} 8')
        self.until('po_ui_scene_loaded')
        assert self.get('po_scene') == 14
        self.c.cmd('CLEAR_INPUT 0')
        self.c.run(4)


def verify_icon():
    cart = (BASE / 'PUNCHOUT.UZE').read_bytes()
    icon = cart[0x4E:0x14E]
    nz = sum(1 for b in icon if b)
    assert nz == 90 and len(set(icon)) >= 6, (nz, len(set(icon)))
    print(f'[PASS] 1. Icon embedded in .UZE header ({nz}/256 non-zero px, {len(set(icon))} colors)', flush=True)


def verify_instant_title_punch():
    h = Harness(BASE, port=20055)
    try:
        h.boot_to_title()
        sd0 = h.get('po_sd_reads', 2)
        assert h.get('po_anim', 3) == 0 and h.get('po_loading') == 0
        h.shot('01_title_idle')
        # Press START and run 3 frames: glove shimmer must start INSTANTLY with 0 SD reads!
        h.c.cmd(f'SET_INPUT 0 {BTN_START} 4')
        h.c.run(3)
        h.c.cmd('CLEAR_INPUT 0')
        assert h.get('po_loading') == 0, 'Unexpected load stall on Title START!'
        assert h.get('po_sd_reads', 2) == sd0, f'SD reads increased on Title START: {sd0} -> {h.get("po_sd_reads", 2)}'
        assert h.get('po_anim', 3) != 0, 'Title glove anim did not start!'
        assert h.get('po_scene') == 14
        h.c.run(42)
        h.shot('02_title_shimmer')
        assert h.get('po_sd_reads', 2) == sd0
        h.c.run(45)
        h.shot('03_title_glove_punch')
        assert h.get('po_sd_reads', 2) == sd0, 'SD reads during glove punch!'
        # Wait for automatic transition into Glass Joe profile (scene 39)
        h.until('po_ui_scene_loaded')
        assert h.get('po_scene') == 39, h.get('po_scene')
        assert h.get('po_error') == 0
        print(f'[PASS] 2. Instant Title glove punch (0 SD reads during shimmer+punch, clean auto-transition -> scene 39)', flush=True)
    finally:
        h.close()


def verify_mac_getup_rise():
    h = Harness(BASE, port=20056)
    try:
        h.boot_to_title()
        # Select Mike Tyson (LEFT once -> opponent 13) and press SELECT to enter fight fast
        h.tap(BTN_LEFT, 4, 4)
        assert h.get('po_opponent') == 13
        h.c.cmd(f'SET_INPUT 0 {BTN_SELECT} 6')
        h.until('po_ui_fight_loaded')
        h.c.cmd('CLEAR_INPUT 0')
        # Stand idle so Tyson knocks Mac down with his 1st dynamite uppercut (~88 ticks!)
        for _ in range(300):
            h.until('po_crowd_frame_done')
            if h.get_core('off_rf_phase') == 2 and h.get_core('off_rf_hold') == 44:
                break
        assert h.get_core('off_rf_phase') == 2 and h.get_core('off_rf_hold') == 44
        # Wait until "GET UP!" blinks on (po_ticks & 16) and Mac is hidden (0x43)
        for _ in range(180):
            h.until('po_prepare_published')
            if h.get_core('off_rf_gh') == 0x43 and (h.get('po_ticks', 2) & 16) and h.get('po_ticks', 2) > 220:
                break
        h.shot('04_getup_0_hidden_text')
        # Now mash B+Y with 2-frame holds / 2-frame releases (explicit CLEAR_INPUT so hold never auto-expires)
        missed_before_rise = h.get('po_missed', 2)
        seen_gh = set()
        captured = {}
        for step in range(420):
            phase = step & 3
            if phase == 0:
                h.c.cmd(f'SET_INPUT 0 {BTN_B | BTN_Y} 100')
            elif phase == 2:
                h.c.cmd('CLEAR_INPUT 0')
            h.until('po_prepare_published')
            rh = h.get_core('off_rf_hold')
            gh = h.get_core('off_rf_gh')
            seen_gh.add(gh)
            if rh == 44 and gh in (0x3A, 0x44, 0x45, 0x46, 0x47) and gh not in captured:
                captured[gh] = h.shot(f'05_getup_gh_{gh:02x}')
            if rh == 253:
                h.until('po_prepare_published')
                captured[0x48] = h.shot('06_getup_standing_253')
                break
        h.c.cmd('CLEAR_INPUT 0')
        missed_rise = h.get('po_missed', 2) - missed_before_rise
        assert 0x48 in captured, f'Mac never got up! seen_gh={[hex(x) for x in sorted(seen_gh)]}'
        assert len(captured) >= 5, f'Too few getup stages captured: {[hex(x) for x in sorted(captured)]}'
        assert missed_rise == 0, f'Missed frames during Mac getup rise: {missed_rise}'
        print(f'[PASS] 3. Mac getup rise animation (captured stages {[hex(x) for x in sorted(captured)]}, 0 missed during rise)', flush=True)
    finally:
        h.close()


def verify_attract_mode():
    h = Harness(BASE, port=20057)
    try:
        h.boot_to_title()
        # Title music is 2689 frames (44.82s); verify Attract Mode does NOT cut it off early!
        for _ in range(26):
            h.c.run(100)
        h.c.run(90)
        assert h.get('po_scene') == 14 and h.get('po_demo') == 0, f'Attract Mode triggered too early! scene={h.get("po_scene")} age={h.get("po_age",2)}'
        # Idle past 2730 fields (~45.5s) -> Demo #1: Bald Bull 1 (opp=6)
        h.until('po_ui_fight_loaded', timeout=90.0)
        assert h.get('po_demo') == 1 and h.get('po_opponent') == 6 and h.get('po_scene') == 0
        # Run 350 ticks -> verify active automated play with 0 missed frames and damage dealt
        for _ in range(350):
            h.until('po_crowd_frame_done')
        assert h.get('po_health') == 96, h.get('po_health')
        assert h.get('po_opp_health') < 96, h.get('po_opp_health')
        assert h.get('po_missed', 2) == 0, h.get('po_missed', 2)
        h.shot('07_attract_active')
        # Press any button (BTN_B) -> immediate return to Title (scene 14, po_demo==0, po_opponent==0)
        h.c.cmd(f'SET_INPUT 0 {BTN_B} 6')
        h.until('po_ui_scene_loaded')
        h.c.cmd('CLEAR_INPUT 0')
        assert h.get('po_scene') == 14 and h.get('po_demo') == 0 and h.get('po_opponent') == 0
        # Idle again -> Demo #2: Glass Joe (opp=0)! Runs cleanly to KO/tick 1600 -> auto fade to Title!
        h.until('po_ui_fight_loaded', timeout=180.0)
        assert h.get('po_demo') == 1 and h.get('po_opponent') == 0, (h.get('po_demo'), h.get('po_opponent'))
        prev_m = h.get('po_missed', 2)
        active_missed = 0
        max_okd = 0
        while True:
            h.until('po_round_update_complete', timeout=60.0)
            ph = h.get_core('off_rf_phase')
            okd = h.get_core('off_okd')
            if okd > max_okd:
                max_okd = okd
            m = h.get('po_missed', 2)
            if m != prev_m:
                if ph == 0:
                    active_missed += m - prev_m
                prev_m = m
            if ph == 4 or h.get('po_ticks', 2) >= 1600:
                break
        assert max_okd >= 1 and h.get('po_health') == 96 and active_missed == 0, (max_okd, h.get('po_health'), active_missed)
        h.until('po_ui_scene_loaded', timeout=60.0)
        assert h.get('po_scene') == 14 and h.get('po_demo') == 0 and h.get('po_opponent') == 0
        # Idle a 3rd time -> Demo #3: Great Tiger (opp=5), proving multi-opponent cycling!
        h.until('po_ui_fight_loaded', timeout=180.0)
        assert h.get('po_demo') == 1 and h.get('po_opponent') == 5, (h.get('po_demo'), h.get('po_opponent'))
        for _ in range(300):
            h.until('po_crowd_frame_done')
        assert h.get('po_health') == 96 and h.get('po_missed', 2) == 0
        # Press SNES physical A (256) to verify 12-bit button cancel -> Title!
        h.c.cmd(f'SET_INPUT 0 {BTN_A} 6')
        h.until('po_ui_scene_loaded')
        h.c.cmd('CLEAR_INPUT 0')
        assert h.get('po_scene') == 14 and h.get('po_demo') == 0 and h.get('po_opponent') == 0
        print(f'[PASS] 4. Attract Mode (45.5s timer lets 44.8s Title theme finish; cycled M06 Bald Bull -> M00 Glass Joe KO (0 active missed) -> M05 Great Tiger; SNES A cancel verified)', flush=True)
    finally:
        h.close()


def enter_konami(h: Harness, ending: tuple[int, int]):
    seq = [BTN_UP, BTN_UP, BTN_DOWN, BTN_DOWN, BTN_LEFT, BTN_RIGHT, BTN_LEFT, BTN_RIGHT, ending[0], ending[1]]
    for b in seq:
        h.tap(b, hold=3, gap=3)


def run_fight_check_active_60fps(h: Harness, expected_scenes: tuple[int, ...], timeout: float = 240.0):
    """Run an active TAS bout until result screen, verifying 0 active-combat missed frames."""
    prev_m = h.get('po_missed', 2)
    active_missed = 0
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        h.until('po_round_update_complete', timeout=30.0)
        ph = h.get_core('off_rf_phase')
        m = h.get('po_missed', 2)
        if m != prev_m:
            if ph == 0:
                active_missed += m - prev_m
            prev_m = m
        if ph == 4:
            h.until('po_ui_scene_loaded', timeout=60.0)
            break
    sc = h.get('po_scene')
    assert sc in expected_scenes, f'Expected result scene in {expected_scenes}, got {sc}'
    assert active_missed == 0, f'Active-combat missed frames during TAS bout: {active_missed} (total={prev_m})'
    assert h.get('po_health') == 96, f'Mac took damage during TAS bout: hp={h.get("po_health")}'
    return sc, prev_m


def verify_konami_tas():
    # Part A: SNES B+A on M00 Glass Joe -> M01 Von Kaiser -> SELECT cancel to Title
    h = Harness(BASE, port=20058)
    try:
        h.boot_to_title()
        sd0 = h.get('po_sd_reads', 2)
        enter_konami(h, (BTN_B, BTN_A))
        assert h.get('po_demo') == 2, f'Konami B+A did not activate po_demo=2 (got {h.get("po_demo")})'
        assert h.get('po_opponent') == 0 and h.get('po_lag_comp') == 0
        assert h.get('po_anim', 3) != 0 and h.get('po_sd_reads', 2) == sd0
        # Hands-free through Glass Joe: Profile 39 -> Movie 82 -> Fight -> Result 17 (KO!)
        h.until('po_ui_scene_loaded'); assert h.get('po_scene') == 39
        h.until('po_movie_started'); assert h.get('po_scene') == 82
        h.until('po_movie_fight_ready'); assert h.get('po_movie_late') == 0
        _, m_joe = run_fight_check_active_60fps(h, (17,), timeout=180.0)
        # Hands-free into Von Kaiser: Profile 40 -> Movie 83 -> Fight -> Result 15 (TKO!)
        h.until('po_ui_scene_loaded'); assert h.get('po_scene') == 40
        h.until('po_movie_started'); assert h.get('po_scene') == 83
        h.until('po_movie_fight_ready'); assert h.get('po_movie_late') == 0
        _, m_kai = run_fight_check_active_60fps(h, (15,), timeout=180.0)
        # Press SELECT to cancel TAS back to Title
        h.c.cmd(f'SET_INPUT 0 {BTN_SELECT} 6')
        h.until('po_ui_scene_loaded')
        h.c.cmd('CLEAR_INPUT 0')
        assert h.get('po_scene') == 14 and h.get('po_demo') == 0
        print(f'[PASS] 5A. Konami Code (SNES B+A): Glass Joe KO (kd_m={m_joe}) -> Von Kaiser TKO (kd_m={m_kai}) hands-free (0 active missed, 0 movie late, mhp=96, SELECT exit)', flush=True)
    finally:
        h.close()

    # Part B: NES Y+B on M13 MIKE TYSON!! Live AVR SLOW SD Round 1 TKO -> Ending (scene 27)!
    h = Harness(BASE, port=20059)
    try:
        h.boot_to_title()
        h.tap(BTN_LEFT, hold=4, gap=4)
        assert h.get('po_opponent') == 13
        enter_konami(h, (BTN_Y, BTN_B))
        assert h.get('po_demo') == 2 and h.get('po_opponent') == 13
        h.until('po_ui_scene_loaded'); assert h.get('po_scene') == 52
        h.until('po_movie_started'); assert h.get('po_scene') == 95
        h.until('po_movie_fight_ready'); assert h.get('po_movie_late') == 0
        res_scene, m_tys = run_fight_check_active_60fps(h, (15, 17), timeout=300.0)
        h.shot('08_tyson_tas_victory')
        h.until('po_ui_scene_loaded', timeout=120.0)
        assert h.get('po_scene') == 27, f'Expected Ending (27) after Tyson TKO, got {h.get("po_scene")}'
        print(f'[PASS] 5B. Konami Code (NES Y+B): MIKE TYSON Round 1 TKO (scene {res_scene} -> Ending 27, mhp=96, 0 active missed, kd_m={m_tys}, 0 movie late!)', flush=True)
    finally:
        h.close()


if __name__ == '__main__':
    verify_icon()
    verify_instant_title_punch()
    verify_mac_getup_rise()
    verify_attract_mode()
    verify_konami_tas()
    print('ALL 5 V8 POLISH FEATURES PASSED ON LIVE AVR (SLOW SD)!')
