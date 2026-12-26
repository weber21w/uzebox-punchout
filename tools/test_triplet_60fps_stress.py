#!/usr/bin/env python3
"""Active-combat 60FPS pacing & pixel-parity stress test across all 14 fighters.

Runs real fighting inputs (punches, head/body combos, dodges, blocks, ducks) in
headless cuzebox without any RAM injection, recording every multi-frame draw
(raster_delta > 1), po_missed, crowd cache misses, and frame screenshots for
exact pixel comparison between baseline and optimized builds.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import time
from pathlib import Path

from pose_avr_test_cpu import load
from test_triplet_loader import ControllerClient

ROOT = Path(__file__).resolve().parents[1]
CUZEBOX = Path('/home/datastream/dev/cuzebox-ex/cuzebox')

# Active fighting input pattern: (uzebox_joy_mask, duration_frames)
# Uzebox masks: B=1, Y=2, SELECT=4, START=8, UP=16, DOWN=32, LEFT=64, RIGHT=128, A=256
ACTIVE_SEQ = [
    (0, 12), (1, 6), (0, 8), (16 | 256, 6), (0, 10),
    (64, 6), (0, 10), (128, 6), (0, 10), (256, 6),
    (0, 8), (16 | 1, 6), (0, 10), (32, 12), (0, 8),
    (64, 8), (0, 6), (1, 6), (0, 6), (256, 6), (0, 12),
]


def load_symbols(base: Path) -> dict:
    elf = base / 'Playable.elf'
    if elf.exists():
        _, syms = load(elf)
        return syms
    syms = {}
    for line in (base / 'symbols.txt').read_text().splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] != 'U':
            try:
                syms[parts[2]] = int(parts[0], 16)
            except ValueError:
                pass
        elif len(parts) == 4:
            try:
                syms[parts[3]] = int(parts[0], 16)
            except ValueError:
                pass
    return syms


def run_stress(base: Path, out: Path, matches: list[int], rounds_repeat: int,
               port: int, slow: bool, capture_ticks: list[int]):
    out.mkdir(parents=True, exist_ok=True)
    sd = out / 'sd'
    sd.mkdir(exist_ok=True)
    if (sd / 'coderom.bin').exists():
        (sd / 'coderom.bin').unlink()
    shutil.copyfile(base / 'PUNCHOUT.UZE', sd / 'PUNCHOUT.UZE')
    symbols = load_symbols(base)

    cfg = out / 'hardware.cfg'
    cfg.write_text(
        'Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\n'
        'RenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\n'
        f'SdTimingPreset={1 if slow else 2}\n'
    )

    results = []
    with subprocess.Popen(
        [str(CUZEBOX), '--headless', '--paused', '--unthrottled',
         '--api-port', str(port), '--config', str(cfg), str(sd / 'PUNCHOUT.UZE')],
        cwd=out, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ) as proc:
        c = ControllerClient(port, proc)
        try:
            def get(name, n=1):
                return int.from_bytes(c.read(symbols[name], n), 'little')

            def until(name, check=True, timeout=60):
                addr = symbols[name] // 2
                if c.cmd('READ_REGS')['pc'] & 32767 == addr:
                    c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {addr}')
                dl = time.monotonic() + timeout
                while time.monotonic() < dl:
                    if c.cmd('GET_STATE')['paused']:
                        pc = c.cmd('READ_REGS')['pc'] & 32767
                        assert pc == addr, (name, hex(pc), hex(addr))
                        return
                    if check:
                        err = get('po_error')
                        assert not err, (name, err, get('po_scene'))
                    time.sleep(0.01)
                raise TimeoutError((name, get('po_error'), get('po_scene')))

            def press(mask, hold=6, gap=4):
                c.cmd(f'SET_INPUT 0 {mask} {hold}')
                c.run(hold)
                c.cmd('CLEAR_INPUT 0')
                c.run(gap)

            until('po_ui_started', False)
            assert c.cmd('MEM_SIZE SPIRAM')['size'] == 131072
            until('po_ui_scene_loaded')
            # Opening -> Title (scene 14) via START
            c.cmd('SET_INPUT 0 8 8')
            until('po_ui_scene_loaded')
            c.cmd('CLEAR_INPUT 0')
            c.run(4)
            assert get('po_scene') == 14

            for match in matches:
                assert get('po_scene') == 14, (match, get('po_scene'))
                for _ in range((match - get('po_opponent')) % 14):
                    press(128)  # RIGHT
                assert get('po_opponent') == match
                # SELECT enters fight directly (fast load, no entrance wait)
                c.cmd('SET_INPUT 0 4 8')
                until('po_ui_fight_loaded')
                c.cmd('CLEAR_INPUT 0')
                assert not get('po_scene') and get('po_opponent') == match

                marker = symbols['po_crowd_frame_done'] // 2
                c.cmd('LOGICAL CLEAR')
                c.cmd(f'LOGICAL CONFIG {marker} {marker} 1 20000000 0')
                tracked = (('po_ticks', 2), ('po_epoch', 1), ('po_pose', 1),
                           ('po_mac', 1), ('po_phase', 1), ('po_missed', 2),
                           ('po_x', 1), ('po_y', 2))
                for name, n in tracked:
                    c.cmd(f'LOGICAL RANGE SRAM {symbols[name] & 4095} {n}')
                for _ in range(rounds_repeat):
                    for mask, dur in ACTIVE_SEQ:
                        c.cmd(f'LOGICAL INPUT {mask} {dur}')
                c.cmd('LOGICAL START 0')
                c.cmd('RESUME')
                dl = time.monotonic() + 90
                while time.monotonic() < dl:
                    assert not get('po_error'), (match, get('po_error'))
                    if get('po_scene') in (15, 16, 17, 18) and get('po_enabled'):
                        c.cmd('PAUSE')
                        break
                    if c.cmd('GET_STATE')['paused']:
                        break
                    time.sleep(0.02)
                c.cmd('LOGICAL STOP')

                trace_path = out / f'm{match:02d}.jsonl'
                trace_path.unlink(missing_ok=True)
                c.cmd(f'LOGICAL EXPORT {trace_path}')
                recs = [json.loads(l) for l in trace_path.read_text().splitlines()][1:]
                rows = []
                for r in recs:
                    b = bytes.fromhex(r['hex'])
                    rows.append(dict(
                        tick=int.from_bytes(b[0:2], 'little'),
                        epoch=b[2], pose=b[3], mac=b[4], phase=b[5],
                        missed=int.from_bytes(b[6:8], 'little'),
                        x=int.from_bytes(b[8:9], 'little', signed=True),
                        y=int.from_bytes(b[9:11], 'little', signed=True),
                    ))
                gaps = [
                    dict(tick=b['tick'], delta=(b['epoch'] - a['epoch']) & 255,
                         pose=b['pose'], mac=b['mac'], x=b['x'], y=b['y'])
                    for a, b in zip(rows, rows[1:])
                    if ((b['epoch'] - a['epoch']) & 255) != 1
                ]
                cw = c.read(symbols['po_storage'] + 536, 16)
                cw_hits = int.from_bytes(cw[4:6], 'little')
                cw_misses = int.from_bytes(cw[6:8], 'little')

                # Optional visual screenshot checksum at end of active sequence
                shot_sha = None
                if capture_ticks and get('po_scene') == 0:
                    c.run(2)
                    shot_path = out / f'm{match:02d}.bmp'
                    c.cmd(f'SCREENSHOT {shot_path}')
                    if shot_path.exists():
                        shot_sha = hashlib.sha256(shot_path.read_bytes()).hexdigest()

                # Stack guard check
                at = symbols['__heap_start'] & 65535
                guard = bytearray()
                while at < 4352:
                    n = min(128, 4352 - at, 4096 - (at & 4095))
                    guard += c.read(at, n)
                    at += n
                stack_free = next((i for i, v in enumerate(guard) if v != 165), len(guard))

                # Trace semantic digest (pose, mac, phase, x, y per tick — excludes epoch/missed)
                sem = hashlib.sha256()
                for r in rows:
                    sem.update(bytes((r['tick'] & 255, r['tick'] >> 8, r['pose'], r['mac'],
                                      r['phase'], r['x'] & 255, r['y'] & 255, (r['y'] >> 8) & 255)))

                rec = dict(
                    match=match, frames=len(rows),
                    gaps=len(gaps), max_delta=max((g['delta'] for g in gaps), default=1),
                    po_missed=get('po_missed', 2),
                    cw_hits=cw_hits, cw_misses=cw_misses,
                    stack_free=stack_free,
                    semantic_sha256=sem.hexdigest(),
                    screenshot_sha256=shot_sha,
                    sample_gaps=gaps[:6],
                )
                results.append(rec)
                print(
                    f"M{match:02d}: frames={rec['frames']:4d} gaps={rec['gaps']:2d} "
                    f"(max={rec['max_delta']}) po_missed={rec['po_missed']:2d} "
                    f"cw_h={cw_hits:3d} cw_m={cw_misses:2d} stack={stack_free:3d} "
                    f"sem={rec['semantic_sha256'][:10]}",
                    flush=True,
                )

                # Return to title (scene 14) cleanly
                if match != matches[-1]:
                    c.cmd('CLEAR_INPUT 0')
                    if get('po_scene') == 0 and get('po_phase') == 4:
                        # Fight ended right as logical trace stopped; let fade_out finish into result scene
                        until('po_ui_scene_loaded')
                        c.run(4)
                    if get('po_scene') == 0:
                        # Pause via SELECT (4), move cursor down to TITLE, press START (8)
                        press(4, 6, 4)
                        press(32, 6, 4)
                        c.cmd('SET_INPUT 0 8 8')
                        until('po_ui_scene_loaded')
                        c.cmd('CLEAR_INPUT 0')
                        c.run(4)
                    else:
                        c.run(6)
                        c.cmd('SET_INPUT 0 4 8')
                        until('po_ui_scene_loaded')
                        c.cmd('CLEAR_INPUT 0')
                        c.run(4)
        finally:
            c.close()
            proc.terminate()

    summary = dict(
        base=str(base),
        slow=slow,
        total_frames=sum(r['frames'] for r in results),
        total_gaps=sum(r['gaps'] for r in results),
        max_delta=max((r['max_delta'] for r in results), default=1),
        total_po_missed=sum(r['po_missed'] for r in results),
        min_stack_free=min((r['stack_free'] for r in results), default=0),
        cases=results,
    )
    (out / 'stress_report.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(
        f"SUMMARY: frames={summary['total_frames']} total_gaps={summary['total_gaps']} "
        f"max_delta={summary['max_delta']} total_po_missed={summary['total_po_missed']} "
        f"min_stack={summary['min_stack_free']}",
        flush=True,
    )
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--matches', type=int, nargs='+', default=list(range(14)))
    p.add_argument('--repeat', type=int, default=6)
    p.add_argument('--port', type=int, default=20095)
    p.add_argument('--slow', action='store_true')
    p.add_argument('--screenshots', action='store_true')
    args = p.parse_args()
    run_stress(args.base.resolve(), args.out.resolve(), args.matches, args.repeat,
               args.port, args.slow, [1] if args.screenshots else [])


if __name__ == '__main__':
    main()
