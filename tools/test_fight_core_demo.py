"""Validate the runtime HUD in an isolated, already-running CUzeBox instance."""
import argparse
import json
from pathlib import Path
import socket
import time


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--project-root', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--port', type=int, default=19001)
    args = p.parse_args()
    root = args.project_root.resolve()
    out = root / 'default/core-test'
    symbols = {}
    for line in (out / 'symbols.txt').read_text().splitlines():
        parts = line.split()
        if len(parts) == 3:
            symbols[parts[2]] = int(parts[0], 16) & 0xFFFF
    results = []
    with socket.create_connection(('127.0.0.1', args.port), timeout=30) as sock:
        wire = sock.makefile('rwb'); wire.readline()
        def cmd(text):
            wire.write((text + '\n').encode()); wire.flush()
            result = json.loads(wire.readline())
            assert result.get('ok'), result
            return result
        def run(frames):
            cmd(f'RUN_FRAMES {frames}')
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                state = cmd('GET_STATE')
                if state['paused'] and not state['run_frames_remaining']: return
                time.sleep(.01)
            raise AssertionError('Emulator did not complete requested frames')
        def read(region, addr, size):
            result = bytearray()
            while len(result) < size:
                current = addr + len(result)
                if region == 'SRAM': current &= 4095
                count = min(128, size - len(result), 4096 - current)
                result.extend(cmd(f'READ_MEM {region} {current} {count}')['values'])
            return bytes(result)
        def var(name, size=1):
            return int.from_bytes(read('SRAM', symbols['core_test_' + name], size), 'little')
        def press(mask):
            cmd(f'SET_INPUT 0 {mask} 2'); run(6)
        cmd('PAUSE'); cmd('EMU_SET frame_limiter 0')
        before_eeprom = read('EEPROM', 0, 2048)
        cmd(f'LOAD_ROM WAIT {root / "default/CORETEST.UZE"}')
        cmd('SET_INPUT 0 0 1')
        for _ in range(60):
            run(5)
            if var('ready') == 0xA5: break
        else: raise AssertionError('Startup failed')
        assert var('page') == 0 and var('match') == 0
        # Upper/lower menu boundaries and all fourteen launch paths.
        press(16); assert var('match') == 0
        cmd(f'SCREENSHOT {out / "menu.png"}')
        for match in range(14):
            assert var('match') == match
            press(8)
            assert var('page') == 1
            start_ticks = var('ticks', 2)
            if match == 0:
                cmd('SET_INPUT 0 256 3'); run(3)
                assert var('action') == 6, ('right body punch', var('action'))
                # A landed punch can hold Mac's animation during hit-stop.
                # Test dodge from a fresh neutral bout instead of assuming a timer.
                press(4); press(8)
                cmd('SET_INPUT 0 64 3'); run(3)
                assert var('action') == 1, ('left dodge', var('action'))
                run(24)
                cmd(f'SCREENSHOT {out / "fight.png"}')
                start_ticks = var('ticks', 2)
            # Mix holds/releases, high and body punches, dodges, and star input.
            for mask in (0, 256, 0, 17, 0, 64, 0, 128, 0, 8):
                cmd(f'SET_INPUT 0 {mask} 36'); run(36)
            ticks = (var('ticks', 2) - start_ticks) & 65535
            missed = var('missed', 2)
            assert abs(ticks - 360) <= 1, (match, ticks)
            assert missed == 0, (match, 'missed video frames', missed)
            results.append(dict(match=match, ticks=ticks, missed=missed,
                                mac_health=var('mac_health'), opponent_health=var('opp_health'),
                                phase=var('phase'), graphics_valid=var('graphics_valid')))
            print(json.dumps(results[-1]), flush=True)
            press(4); assert var('page') == 0
            press(32); assert var('match') == min(13, match + 1)
        press(8)
        cmd('SCANLINE_PROFILE ENABLE'); run(3)
        rows = []
        for start in range(24, 240, 16):
            rows.extend(cmd(f'SCANLINE_PROFILE ROWS {start} {min(16, 240-start)}')['rows'])
        assert all(r['valid'] and r['line_cycles'] == 1820 and not r['overrun'] for r in rows)
        cmd('SCANLINE_PROFILE DISABLE')
        heap = symbols['__heap_start']
        remaining = read('SRAM', heap, 0x1100 - heap)
        untouched = next((i for i, b in enumerate(remaining) if b != 0xA5), len(remaining))
        assert untouched >= 128, ('stack headroom too small', untouched)
        assert read('EEPROM', 0, 2048) == before_eeprom, 'Practice modified EEPROM'
        report = dict(passed=True, matches=results, gameplay_frames_checked=14*360,
                      controls=True, navigation=True, active_scanlines_checked=len(rows),
                      scanline_cycles=1820, minimum_untouched_stack_gap_bytes=untouched,
                      eeprom_unchanged=True,
                      scope='AVR core with simple HUD; provisional gameplay, no NES parity claim or final graphics/audio timing')
        (out / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
