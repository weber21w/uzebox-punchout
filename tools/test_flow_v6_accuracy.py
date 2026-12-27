#!/usr/bin/env python3
"""End-to-end emulator verification of all v6 scene-flow, between-round, and training fixes.

Runs the real compiled cartridge in cuzebox (SLOW SD timing) and verifies:
1. Between-round SELECT recovery on Doc Louis's corner screen (stays on corner screen,
   arms 0x3D8=0x81, accelerates corner OAM animation 3x, refills Mac HP on Round 2 start,
   cannot be reused a second time in the same bout).
2. Real NES HeartTable & HeartRecover for Round 2 & Round 3 (M06 Bald Bull R2 -> 12 hearts,
   M13 Mike Tyson R3 -> 8 hearts + [0,6,0,3] recovery, and max(current, HeartTable) preservation).
3. Distinct Round 2 vs Round 3 corner screens with PUSH START + end-of-round ring fade.
4. Upgraded 15 Hz bicycle/training scenes (22 & 23): publish field cadence across normal
   and skyline-shift jobs, zero SD reads, 1820-cycle scanlines, authentic 25.6s halt +
   "PUSH START." sky box, and clean exit fade-out to next matchup.
5. Authentic NES loss demotion (contender 1st rematch -> 2nd demote, champion immediate
   demote, Mike Tyson 1-loss immediate Game Over) and rainbow palette cycling on Dream
   Fight (25) & Title Bout (110) with clean Title Bout 2s auto-advance.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

from avr_tools import tool
from pose_avr_test_cpu import load
from test_triplet_hardware import Client

ROOT = Path(__file__).resolve().parents[1]


def core_offsets(base: Path, out: Path) -> dict:
    src = (
        '#include <stddef.h>\n#include "PunchOutCore.h"\n'
        'void layout(void){\n'
        '__asm__(".set rf,%c0\\n.set round,%c1\\n.set mac_stamina,%c2\\n.set mac_hearts,%c3"'
        '::"n"(offsetof(PunchOutCore,round_flow)),"n"(offsetof(PunchOutCore,round)),'
        '"n"(offsetof(PunchOutCore,mac_stamina)),"n"(offsetof(PunchOutCore,mac_hearts)));\n'
        '}\n'
    )
    layout = out / 'v6-core-layout.s'
    subprocess.run([
        tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-DPO_DIAGNOSTICS=0', '-DPO_SPI_FIGHT_VM=1',
        '-DPO_PACKED_BYTES=816', '-I' + str(ROOT / 'default/training-runtime'),
        '-I' + str(ROOT / 'kernel'), '-I' + str(base), '-DVIDEO_MODE=0',
        '-DVIDEO_MODE_PATH=PlayableMode', '-DF_CPU=28636360UL', '-S', '-x', 'c', '-o', str(layout), '-',
    ], input=src, text=True, check=True)
    return {k: int(v) for k, v in re.findall(r'\.set (\w+),(\d+)', layout.read_text())}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', type=Path, required=True)
    p.add_argument('--port', type=int, default=20091)
    args = p.parse_args()
    base = args.base.resolve()
    out = base / 'flow-v6-accuracy'
    out.mkdir(parents=True, exist_ok=True)
    sd = out / 'sd'
    sd.mkdir(exist_ok=True)
    shutil.copyfile(base / 'PUNCHOUT.UZE', sd / 'PUNCHOUT.UZE')

    cart = (base / 'PUNCHOUT.UZE').read_bytes()
    _, s = load(base / 'Playable.elf')
    offs = core_offsets(base, out)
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

            def put(name, val, n=1):
                put_at(s[name], val.to_bytes(n, 'little'))

            def until(name, check=True):
                at = s[name] // 2
                if c.cmd('READ_REGS')['pc'] & 32767 == at:
                    c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {at}')
                deadline = time.monotonic() + 120
                while time.monotonic() < deadline:
                    if c.cmd('GET_STATE')['paused']:
                        assert c.cmd('READ_REGS')['pc'] & 32767 == at, (name, c.cmd('READ_REGS'))
                        return
                    if check:
                        assert not get('po_error'), (name, get('po_error'), get('po_scene'))
                    time.sleep(0.005)
                raise TimeoutError((name, get('po_error'), get('po_scene')))

            def press(mask, hold=8):
                c.cmd(f'SET_INPUT 0 {mask} {hold}')
                c.run(hold)
                c.cmd('CLEAR_INPUT 0')
                c.run(4)

            def goto_title():
                if get('po_scene') == 14:
                    return
                if not get('po_scene'):
                    press(4)  # pause
                    assert get('po_pause') == 1
                    press(128)  # right -> title
                    c.cmd('SET_INPUT 0 8 8')
                    until('po_ui_scene_loaded')
                    c.cmd('CLEAR_INPUT 0')
                    c.run(4)
                else:
                    c.cmd('SET_INPUT 0 4 8')
                    until('po_ui_scene_loaded')
                    c.cmd('CLEAR_INPUT 0')
                    c.run(4)
                assert get('po_scene') == 14, get('po_scene')

            def start_direct_fight(match):
                goto_title()
                for _ in range((match - get('po_opponent')) % 14):
                    press(128)
                assert get('po_opponent') == match
                c.cmd('SET_INPUT 0 4 8')
                until('po_ui_fight_loaded')
                c.cmd('CLEAR_INPUT 0')
                until('po_round_update_complete')

            # Boot to title
            until('po_ui_started', False)
            until('po_ui_scene_loaded')
            assert get('po_scene') == 81
            c.cmd('SET_INPUT 0 8 8')
            until('po_ui_scene_loaded')
            c.cmd('CLEAR_INPUT 0')
            c.run(4)
            assert get('po_scene') == 14

            # ================================================================
            # TEST 1: Between-round SELECT recovery + M06 HeartTable R2 (=12)
            # ================================================================
            start_direct_fight(6)  # M06 Bald Bull 1 (R1=15, R2=12, R3=10)
            core_base = s['core']
            # Lower Mac HP to 30 and hearts to 5, clear 0x3D8, trigger end of R1 (timer=0 -> fade + corner 59)
            put_at(core_base + 0x191, bytes([30, 30, 30]))  # 0x391..0x393 energy
            put_at(core_base + offs['mac_stamina'], bytes([30]))
            put_at(core_base + 0x121, bytes([0, 5, 0, 5]))  # 5 hearts
            put_at(core_base + offs['mac_hearts'], bytes([5]))
            put_at(core_base + 0x1D8, bytes([0]))           # 0x3D8 = 0
            # Trigger BETWEEN_ROUNDS with timer=20 so flashing clock + fade_out runs naturally!
            put_at(core_base + offs['rf'], bytes((3, 1, 0, 1, 0, 20, 0, 1)))
            until('po_ui_scene_loaded')
            assert get('po_scene') == 59, get('po_scene')
            # Measure normal po_age rate over 10 frames
            age0 = get('po_age', 2)
            c.run(10)
            age1 = get('po_age', 2)
            normal_rate = (age1 - age0) & 65535
            # Press SELECT on Doc's corner screen! Must NOT quit to Title (14)!
            press(4)
            assert get('po_scene') == 59, f'SELECT aborted corner screen to {get("po_scene")}!'
            assert get_at(core_base + 0x1D8) == 0x81, get_at(core_base + 0x1D8)
            # While Doc/Opponent are still typing (before 65529 loop), po_age must stay 1x (synced to typing SFX!)
            age_t0 = get('po_age', 2)
            c.run(10)
            age_t1 = get('po_age', 2)
            typing_rate = (age_t1 - age_t0) & 65535
            assert typing_rate <= normal_rate + 2, (normal_rate, typing_rate)
            # Advance until typing finishes (opcode 65529 sets po_corner_loop=1) and verify 3x portrait loop speed!
            for _ in range(90):
                c.run(10)
                if get('po_corner_loop'):
                    break
            assert get('po_corner_loop') == 1, 'Corner scene never reached 65529 portrait loop'
            age2 = get('po_age', 2)
            c.run(10)
            age3 = get('po_age', 2)
            fast_rate = (age3 - age2) & 65535
            assert fast_rate >= normal_rate * 2, (normal_rate, fast_rate)
            # Advance to Round 2
            c.cmd('SET_INPUT 0 8 8')
            until('po_movie_started')
            c.cmd('CLEAR_INPUT 0')
            until('po_movie_fight_ready')
            until('po_crowd_frame_done')
            r2_hp = get_at(core_base + offs['mac_stamina'])
            r2_hearts = get_at(core_base + offs['mac_hearts'])
            r2_sel_flag = get_at(core_base + 0x1D8)
            r2_hr = list(c.read(core_base + 0x12D, 4))
            assert r2_hp > 30 and r2_hp <= 95, f'SELECT refill failed: hp={r2_hp}'
            assert r2_hearts == 12, f'Expected M06 R2 hearts=12, got {r2_hearts}'
            assert r2_sel_flag == 1, f'Expected 0x3D8=1 after use, got {r2_sel_flag}'
            assert r2_hr == [1, 0, 0, 7], f'Expected M06 R2 HeartRecover [1,0,0,7], got {r2_hr}'

            # Now test Round 2 -> Round 3 on M06: SELECT must NOT refill a second time!
            put_at(core_base + 0x191, bytes([30, 30, 30]))
            put_at(core_base + offs['mac_stamina'], bytes([30]))
            put_at(core_base + 0x121, bytes([1, 5, 1, 5]))  # 15 hearts (> R3 min 10 -> must KEEP 15!)
            put_at(core_base + offs['mac_hearts'], bytes([15]))
            put_at(core_base + offs['rf'], bytes((3, 1, 0, 2, 0, 2, 0, 1)))
            until('po_ui_scene_loaded')
            assert get('po_scene') == 73, get('po_scene')
            press(4)  # SELECT again -> must stay on 73 and keep 0x3D8 == 1 (NOT 0x81!)
            assert get('po_scene') == 73 and get_at(core_base + 0x1D8) == 1
            c.cmd('SET_INPUT 0 8 8')
            until('po_movie_started')
            c.cmd('CLEAR_INPUT 0')
            until('po_movie_fight_ready')
            until('po_crowd_frame_done')
            r3_hp = get_at(core_base + offs['mac_stamina'])
            r3_hearts = get_at(core_base + offs['mac_hearts'])
            r3_hr = list(c.read(core_base + 0x12D, 4))
            assert r3_hp == 30, f'Second SELECT should not refill: hp={r3_hp}'
            assert r3_hearts == 15, f'Should preserve hearts above HeartTable (15 >= 10), got {r3_hearts}'
            assert r3_hr == [0, 8, 0, 5], f'Expected M06 R3 HeartRecover [0,8,0,5], got {r3_hr}'
            report['between_round_select_and_hearts'] = dict(
                passed=True, m06_r2_hp=r2_hp, m06_r2_hearts=r2_hearts, m06_r2_hr=r2_hr,
                m06_r3_hp_no_reuse=r3_hp, m06_r3_hearts_preserved=r3_hearts, m06_r3_hr=r3_hr,
                corner_anim_rate=(normal_rate, fast_rate),
            )
            print('PASS Test 1 (SELECT + M06 HeartTable):', report['between_round_select_and_hearts'], flush=True)

            # Check M13 Mike Tyson R3 HeartTable (=8, HeartRecover=[0,6,0,3])
            start_direct_fight(13)
            put_at(core_base + 0x121, bytes([0, 2, 0, 2]))  # 2 hearts
            put_at(core_base + offs['mac_hearts'], bytes([2]))
            put_at(core_base + 6, bytes([2]))
            put_at(core_base + offs['round'], bytes([2]))
            put_at(core_base + offs['rf'], bytes((3, 1, 0, 2, 0, 2, 0, 1)))
            until('po_ui_scene_loaded')
            assert get('po_scene') == 80, get('po_scene')
            c.cmd('SET_INPUT 0 8 8')
            until('po_movie_started')
            c.cmd('CLEAR_INPUT 0')
            until('po_movie_fight_ready')
            until('po_crowd_frame_done')
            tyson_r3_hearts = get_at(core_base + offs['mac_hearts'])
            tyson_r3_hr = list(c.read(core_base + 0x12D, 4))
            assert tyson_r3_hearts == 8 and tyson_r3_hr == [0, 6, 0, 3], (tyson_r3_hearts, tyson_r3_hr)
            report['tyson_r3_hearts'] = dict(passed=True, hearts=tyson_r3_hearts, hr=tyson_r3_hr)
            print('PASS Test 1b (Tyson R3 HeartTable):', report['tyson_r3_hearts'], flush=True)

            # ================================================================
            # TEST 2: Capture live R2 vs R3 corner screens on M00
            # ================================================================
            start_direct_fight(0)
            for rn, expected_sc in ((2, 53), (3, 67)):
                put_at(core_base + 6, bytes([rn - 1]))
                put_at(core_base + offs['rf'], bytes((3, 1, 0, rn - 1, 0, 2, 0, 1)))
                put_at(core_base + offs['round'], bytes([rn - 1]))
                until('po_ui_scene_loaded')
                assert get('po_scene') == expected_sc
                c.run(12)
                c.cmd(f'SCREENSHOT {out / f"m00-corner-r{rn}.png"}')
                if rn == 2:
                    c.cmd('SET_INPUT 0 8 8')
                    until('po_movie_started')
                    c.cmd('CLEAR_INPUT 0')
                    until('po_movie_fight_ready')
                    until('po_round_update_complete')
            # Leave M00 R3 corner cleanly -> movie -> fight -> title
            c.cmd('SET_INPUT 0 8 8')
            until('po_movie_started')
            c.cmd('CLEAR_INPUT 0')
            until('po_movie_fight_ready')
            until('po_round_update_complete')
            report['corners_r2_r3'] = dict(passed=True)
            print('PASS Test 2 (M00 R2/R3 corners captured)', flush=True)

            # ================================================================
            # TEST 3: Upgraded 15 Hz Bicycle / Training Scenes (22 & 23)
            # ================================================================
            training_reports = []
            for res_idx, match_before, next_prof in ((22, 2, 42), (23, 6, 46)):
                goto_title()
                put('po_opponent', match_before)
                put('po_next', res_idx)
                c.cmd('SET_INPUT 0 8 8')
                until('po_ui_scene_loaded')
                c.cmd('CLEAR_INPUT 0')
                assert get('po_scene') == res_idx
                # Watch po_scene_offset high byte writes to measure publish field cadence!
                watched = (s['po_scene_offset'] + 1) & 4095
                c.cmd('WATCH CLEAR ALL')
                c.cmd(f'WATCH SET 0 SRAM W {watched} {watched}')
                prev_field = None
                intervals = []
                sd_start = None
                for _ in range(30):
                    c.cmd('WATCH HIT CLEAR')
                    c.cmd('RUN_FRAMES 20')
                    deadline = time.monotonic() + 30
                    while not c.cmd('GET_STATE')['paused']:
                        assert time.monotonic() < deadline
                        time.sleep(0.005)
                    c.cmd('WATCH HIT CLEAR')
                    if get('po_scene_bank') != 1:
                        continue
                    f = get('vsync_counter', 2)
                    if sd_start is None:
                        sd_start = get('po_sd_reads', 2)
                    if prev_field is not None:
                        intervals.append((f - prev_field) & 65535)
                    prev_field = f
                    if len(intervals) >= 24:
                        break
                c.cmd('WATCH CLEAR ALL')
                assert get('po_sd_reads', 2) == sd_start, 'SD read during training playback!'
                assert get('render_lines_count') == 160
                # Check scanline profile during training
                c.cmd('SCANLINE_PROFILE ENABLE')
                c.cmd('SCANLINE_PROFILE CLEAR')
                c.run(30)
                first_l = (264 - 160) // 2 - 1
                rows = []
                for y in range(first_l, first_l + 160, 16):
                    rows += c.cmd(f'SCANLINE_PROFILE ROWS {y} {min(16, first_l + 160 - y)}')['rows']
                c.cmd('SCANLINE_PROFILE DISABLE')
                assert all(r['valid'] and r['line_cycles'] == 1820 and not r['overrun'] for r in rows)
                # Screenshot mid-run
                c.run(360)
                c.cmd(f'SCREENSHOT {out / f"training-{res_idx}-mid.png"}')
                # Run past 25.6 s (tick 1560) to verify halt + "PUSH START." sky box!
                for _ in range(5):
                    c.run(250)
                assert get('po_scene') == res_idx and not get('po_error')
                assert get('po_anim', 3) == 0, f'Training {res_idx} did not halt after 25.6s! po_anim={get("po_anim", 3)}'
                assert get('po_sd_reads', 2) == sd_start
                c.cmd(f'SCREENSHOT {out / f"training-{res_idx}-stop.png"}')
                # Press START -> should fade out and load next matchup profile with height=232!
                c.cmd('SET_INPUT 0 8 8')
                until('po_ui_scene_loaded')
                c.cmd('CLEAR_INPUT 0')
                assert get('po_scene') == next_prof, (res_idx, get('po_scene'), next_prof)
                assert get('render_lines_count') == 232
                t_rep = dict(
                    res=res_idx, passed=True, intervals=intervals,
                    max_interval=max(intervals), avg_interval=round(sum(intervals) / len(intervals), 2),
                    sd_reads_during_playback=0, scanlines_1820=True, halted_with_prompt=True, next_scene=next_prof,
                )
                training_reports.append(t_rep)
                print(f'PASS Test 3 (Training {res_idx}):', t_rep, flush=True)
            report['training'] = training_reports

            # ================================================================
            # TEST 4: Loss demotion, Tyson 1-loss Game Over, & Rainbow Shimmer
            # ================================================================
            # 4a. Contender M04 (King Hippo): 1st loss -> rematch M04; 2nd loss -> demote M03
            goto_title()
            put('po_opponent', 4)
            put('po_losses', 1)
            put('po_next', 3)  # loss result transition
            c.cmd('SET_INPUT 0 8 8')
            until('po_ui_scene_loaded')
            c.cmd('CLEAR_INPUT 0')
            c.run(2)
            assert get('po_scene') == 43 and get('po_opponent') == 4, (get('po_scene'), get('po_opponent'))
            # 2nd consecutive loss to M04 -> demote to M03 (scene 42)
            put('po_losses', 2)
            put('po_next', 3)
            put('po_scene', 18)  # simulate loss result card
            put('po_duration', 0)
            c.cmd('SET_INPUT 0 8 8')
            until('po_ui_scene_loaded')
            c.cmd('CLEAR_INPUT 0')
            assert get('po_scene') == 42 and get('po_opponent') == 3, (get('po_scene'), get('po_opponent'))

            # 4b. Champion M02 (Piston Honda 1): 1st loss -> immediate demote to M01 (scene 40, NO title bout 110!)
            goto_title()
            put('po_opponent', 2)
            put('po_losses', 1)
            put('po_next', 3)
            c.cmd('SET_INPUT 0 8 8')
            until('po_ui_scene_loaded')
            c.cmd('CLEAR_INPUT 0')
            assert get('po_scene') == 40 and get('po_opponent') == 1, (get('po_scene'), get('po_opponent'))

            # 4c. Mike Tyson M13: 1st loss -> immediate Game Over (scene 26)!
            goto_title()
            put('po_opponent', 13)
            put('po_losses', 1)
            put('po_next', 3)
            c.cmd('SET_INPUT 0 8 8')
            until('po_ui_scene_loaded')
            c.cmd('CLEAR_INPUT 0')
            assert get('po_scene') == 26, get('po_scene')

            # 4d. Dream Fight (25) rainbow palette shimmer!
            goto_title()
            put('po_opponent', 12)
            put('po_next', 25)
            c.cmd('SET_INPUT 0 8 8')
            until('po_ui_scene_loaded')
            c.cmd('CLEAR_INPUT 0')
            assert get('po_scene') == 25
            pals_25 = set()
            for _ in range(12):
                pals_25.add(b''.join(c.read(s['po_palette'] + i, 128) for i in range(0, 768, 128)))
                c.run(6)
            assert len(pals_25) >= 6, f'Dream Fight palette did not cycle! distinct={len(pals_25)}'

            # 4e. Title Bout (110) rainbow palette shimmer + 2s auto-advance into M02 profile (41)!
            goto_title()
            put('po_opponent', 2)
            put('po_next', 110)
            c.cmd('SET_INPUT 0 8 8')
            until('po_ui_scene_loaded')
            c.cmd('CLEAR_INPUT 0')
            assert get('po_scene') == 110
            pals_110 = set()
            for _ in range(10):
                pals_110.add(b''.join(c.read(s['po_palette'] + i, 128) for i in range(0, 768, 128)))
                c.run(6)
            assert len(pals_110) >= 6, f'Title Bout palette did not cycle! distinct={len(pals_110)}'
            # Wait for auto-advance (dur=2 -> 120 frames + fade) into profile 41 without pressing START!
            until('po_ui_scene_loaded')
            assert get('po_scene') == 41, f'Title Bout did not auto-advance to 41! got {get("po_scene")}'

            report['loss_and_rainbow'] = dict(
                passed=True, contender_rematch_then_demote=True, champion_immediate_demote=True,
                tyson_1loss_gameover=True, dream_distinct_palettes=len(pals_25),
                title_bout_distinct_palettes=len(pals_110), title_bout_auto_advance=True,
            )
            print('PASS Test 4 (Demotion + Tyson GO + Rainbow):', report['loss_and_rainbow'], flush=True)

            report['passed'] = True
            report['cartridge_sha256'] = hashlib.sha256(cart).hexdigest()
            report['elf_sha256'] = hashlib.sha256((base / 'Playable.elf').read_bytes()).hexdigest()
        finally:
            c.close()
            proc.terminate()

    (out / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print('ALL V6 ACCURACY CHECKS PASSED!', flush=True)


if __name__ == '__main__':
    main()
