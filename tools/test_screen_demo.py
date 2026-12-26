"""Validate the screen preview in an already-running CUzeBox API instance."""
import argparse
import json
from pathlib import Path
import re
import socket
import time


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--project-root', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--port', type=int, default=19001)
    args = p.parse_args()
    root = args.project_root.resolve()
    out = root / 'default/screens'
    linkmap = (out / 'Screens.map').read_text()
    assets = (out / 'screen_assets.h').read_text()
    def address(name):
        return int(re.search(r'0x([0-9a-f]+)\s+' + name + r'\s', linkmap)[1], 16) & 0xFFFF
    def array(name):
        match = re.search(name + r'\[\] PROGMEM = \{(.*?)\};', assets, re.S)
        return [int(x) for x in match[1].replace('\n', '').split(',') if x]
    maps, offsets, tiles = array('screen_maps'), array('screen_offsets'), bytes(array('screen_tiles'))
    expected = []
    for offset in offsets:
        pointers, ids = bytearray(), []
        while len(ids) < 840:
            count, lo, hi = maps[offset:offset + 3]
            ids.extend([lo | hi << 8] * count)
            offset += 3
        assert len(ids) == 840
        for tile in ids:
            pointers.extend((address('screen_tiles') + tile * 64).to_bytes(2, 'little'))
        expected.append(bytes(pointers))
        # Also reconstruct all pixels from tiles and the compressed map.
        pixels = bytes(tiles[ids[(y // 8) * 30 + x // 8] * 64 + y % 8 * 8 + x % 8]
                       for y in range(224) for x in range(240))
        scene = json.loads((out / 'assets.json').read_text())['scenes'][len(expected) - 1]['name']
        assert pixels == (out / (scene + '.rgb332')).read_bytes(), scene

    with socket.create_connection(('127.0.0.1', args.port), timeout=20) as sock:
        wire = sock.makefile('rwb')
        wire.readline()
        def cmd(text):
            wire.write((text + '\n').encode()); wire.flush()
            result = json.loads(wire.readline())
            assert result.get('ok'), result
            return result
        def run(frames):
            cmd(f'RUN_FRAMES {frames}')
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                state = cmd('GET_STATE')
                if state['paused'] and not state['run_frames_remaining']:
                    return
                time.sleep(.01)
            raise AssertionError('emulator timeout')
        def read(addr, size):
            return b''.join(bytes(cmd(f'READ_MEM SRAM {(addr + i) & 4095} {min(128, size - i)}')['values'])
                            for i in range(0, size, 128))
        def eeprom():
            return b''.join(bytes(cmd(f'READ_MEM EEPROM {i} 128')['values'])
                            for i in range(0, 2048, 128))
        def check(scene):
            assert read(address('screen_scene'), 1) == bytes((scene,))
            assert read(address('vram'), 1680) == expected[scene], f'VRAM scene {scene}'
        def press(mask):
            cmd(f'SET_INPUT 0 {mask} 2'); run(5)
        cmd('PAUSE'); cmd('EMU_SET frame_limiter 0')
        saved = eeprom()
        cmd(f'LOAD_ROM WAIT {root / "default/SCREENS.UZE"}')
        cmd('SET_INPUT 0 0 1')
        # Loading can include bootloader/kernel startup; a zero scene variable
        # alone does not prove main() has installed the title pointers yet.
        for _ in range(60):
            run(5)
            if read(address('vram'), 1680) == expected[0]:
                break
        else:
            raise AssertionError('title did not finish initializing in 300 frames')
        check(0)
        for scene in range(6):
            check(scene)
            cmd(f'SCREENSHOT {out / ("emulator-" + str(scene) + ".png")}')
            press(128)
        check(0)  # Right wraps the gallery to title.
        press(32); check(1)  # Down selects Continue preview.
        press(16); check(0)
        press(64); check(5)  # Left wraps backwards.
        press(4); check(0)  # Select returns to title.
        press(32); press(8)  # Open the match list from the second title screen.
        assert read(address('screen_page'), 1) == b'\x01'
        for match in range(1, 14):
            press(32)
            assert read(address('screen_match'), 1) == bytes((match,))
        press(32)
        press(8)
        assert read(address('screen_requested_match'), 1) == b'\x0d'
        press(4); check(0)
        assert eeprom() == saved
        cmd('SCANLINE_PROFILE ENABLE'); run(3)
        rows = []
        for start in range(24, 240, 16):
            rows.extend(cmd(f'SCANLINE_PROFILE ROWS {start} {min(16, 240 - start)}')['rows'])
        assert all(r['valid'] and r['line_cycles'] == 1820 and r['overrun'] == 0 for r in rows)
        cmd('SCANLINE_PROFILE DISABLE')
        report = dict(scenes_checked=6, tile_pointers_checked=5040,
                      reconstructed_pixels_checked=6 * 240 * 224,
                      navigation=True, all_matches_selectable=True, eeprom_unchanged=True,
                      active_scanlines_checked=len(rows), scanline_cycles=1820,
                      scope='Static screen maps, navigation, and Uzebox timing; not full NES scene-flow parity.')
        (out / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
