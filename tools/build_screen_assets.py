"""Recover title/result setup images by executing the user's NES ROM.

This produces a finite screen preview, not a replacement for scene/game logic.
Only vblank waits are bypassed; PPU commands and sprite expansion execute from
the original ROM. Statistics are seeded explicitly for the result examples.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--project-root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    root = args.project_root.resolve()
    out = args.out or root / 'default/screens'
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(root / 'tools'))
    from extract_presentation_backgrounds import PpuMemory
    from extract_palette_profiles import NES_RGB, rgb_to_uzebox332
    from mini6502 import CPU
    from PIL import Image

    rom = (root / 'assets/punchout.nes').read_bytes()
    assert rom[:4] == b'NES\x1a' and rom[4:6] == bytes((8, 16)) and not rom[6] & 4
    prg, chr_rom = rom[16:131088], rom[131088:]

    class Memory(PpuMemory):
        def __init__(self):
            super().__init__()
            self.banks = [0] * 4
            self[0xA000:] = prg[13 * 8192:]
            self[0x8000:0xA000] = prg[12 * 8192:13 * 8192]
            assert self[0xAF02:0xAF06] == bytes.fromhex('a901851f')
            # Offline setup: omit only the interrupt-driven wait.
            self[0xAF02:0xAF03] = b'\x60'
            self[0xAF04:0xAF05] = b'\x60'

        def __setitem__(self, key, value):
            if not isinstance(key, slice):
                if key == 0xA000:
                    bank = value & 15
                    self[0x8000:0xA000] = prg[bank * 8192:(bank + 1) * 8192]
                    return
                if key in (0xB000, 0xC000, 0xD000, 0xE000):
                    self.banks[(key - 0xB000) // 4096] = value & 31
                    return
            super().__setitem__(key, value)

    def render(m, initial_high=0, sprites_only=False):
        palette = bytearray(m[0x480:0x4A0])
        # $AF0B uploads all 32 bytes. NES $3F10/$14/$18/$1C mirror BG entries.
        for i in range(0, 16, 4):
            palette[i] = palette[i + 16]
        banks = m.banks.copy()
        banks[1] = m[0xA9] & 31  # NMI commits the sprite expander's bank shadow.
        assert banks[0] == banks[1], 'these scenes do not need low-table latch switching'
        assert m[0x10] & 0x38 == 0x10, 'expected 8x8 sprites, high BG table'
        assert m[0x13] == m[0x14] == m[0x20] == m[0x21] == 0
        pixels = bytearray(256 * 240)
        high = initial_high
        for y in range(240):
            bg = bytearray(256)
            for column in range(34):
                # The extra two fetches also affect MMC2. The source scenes
                # use either vertical (title) or horizontal (results) mirroring.
                nt = (column // 32) if m[0x12] == 0 else 0
                tx = column % 32
                base = 0x2000 + nt * 1024
                tile = m.ppu[base + (y // 8) * 32 + tx]
                attr = m.ppu[base + 960 + (y // 32) * 8 + tx // 4]
                pal = (attr >> (((y // 8 & 2) << 1) | (tx & 2))) & 3
                off = banks[2 + high] * 4096 + tile * 16 + y % 8
                for dx in range(8):
                    x = column * 8 + dx
                    if x >= 256:
                        break
                    bit = 7 - dx
                    value = ((chr_rom[off] >> bit) & 1) | (((chr_rom[off + 8] >> bit) & 1) << 1)
                    bg[x] = pal * 4 + value if value else 0
                if tile in (0xFD, 0xFE):
                    high = tile - 0xFD
            if sprites_only: bg = bytearray(256)
            row = bytearray(bg)
            owned = bytearray(256)
            selected = [i for i in range(64) if 0 <= y - (m[0x200 + i * 4] + 1) < 8][:8]
            for i in selected:
                sy, tile, attr, sx = m[0x200 + i * 4:0x204 + i * 4]
                dy = y - sy - 1
                if attr & 0x80:
                    dy = 7 - dy
                off = banks[1] * 4096 + tile * 16 + dy
                for dx in range(8):
                    x = sx + dx
                    if x >= 256:
                        break
                    bit = dx if attr & 0x40 else 7 - dx
                    value = ((chr_rom[off] >> bit) & 1) | (((chr_rom[off + 8] >> bit) & 1) << 1)
                    if not value or owned[x]:
                        continue
                    owned[x] = 1
                    if not (attr & 0x20 and bg[x] & 3):
                        row[x] = 16 + (attr & 3) * 4 + value
            pixels[y * 256:(y + 1) * 256] = bytes(palette[v] & 63 for v in row)
        # Same central 240 columns as the fight demo, with NES overscan cropped.
        return bytes(pixels[y * 256 + x] for y in range(8, 232) for x in range(8, 248))

    m = Memory(); m[0x10] = 0x10; m[6] = 2
    cpu = CPU(m); cpu.call(0xAA6E); cpu.call(0xB70B,maxsteps=500000)
    # Extract the first nametable portrait for the simplified corner layout.
    m[0x13] = m[0x14] = m[0x20] = m[0x21] = 0
    corner = render(m)
    (out/'corner.rgb332').write_bytes(bytes(rgb_to_uzebox332(NES_RGB[v]) for v in corner))
    specs = [('title_new', None, 0, 5), ('title_continue', None, 0, 6),
             ('win_ko', 0, 0xFE, 0), ('win_tko', 0, 0xFC, 0),
             ('loss', 1, 0xFD, 0), ('champion', 2, 0xFE, 0)]
    tiles, tile_ids, maps, entries = [], {}, [], []
    packed_tiles, packed_ids, packed_maps, palettes = [], {}, [], []
    for name, kind, status, selection in specs:
        m = Memory()
        m[0x10] = 0x10
        m[0] = status
        m[6] = 1  # Round 1
        m[9] = 0  # Minor circuit, first matchup
        m[0x306:0x308] = bytes((0x12, 0x34))
        m[0x30B:0x30F] = bytes((2, 0x25, 4, 5))  # Display 1:34
        cpu = CPU(m)
        cpu.call(0xAA6E)
        if kind is None:
            cpu.call(0xB6CB, maxsteps=500000)
            cpu.a = selection
            cpu.call(0xBC5F)
        else:
            m[0x3D3] = kind
            cpu.call(0xB957, maxsteps=500000)
        nes = render(m)
        assert nes == render(m, 1), 'visible output depends on unknown initial latch'
        if kind is not None:
            (out / (name + '_sprites.rgb332')).write_bytes(bytes(rgb_to_uzebox332(NES_RGB[v]) for v in render(m, sprites_only=True)))
        rgb = bytes(rgb_to_uzebox332(NES_RGB[v]) for v in nes)
        image = Image.new('RGB', (240, 224))
        image.putdata([NES_RGB[v] for v in nes])
        image.save(out / (name + '.png'))
        (out / (name + '.rgb332')).write_bytes(rgb)
        # Give blank/background and white text stable roles across scenes so
        # the packed atlas can share glyphs even when the backdrop changes.
        palette = []
        for color in (rgb[0], rgb_to_uzebox332(NES_RGB[0x30]), *sorted(set(rgb))):
            if color in rgb and color not in palette:
                palette.append(color)
        assert len(palette) <= 16
        palettes.append(palette + [0] * (16 - len(palette)))
        ids, pids = [], []
        for ty in range(28):
            for tx in range(30):
                tile = bytes(rgb[(ty * 8 + y) * 240 + tx * 8 + x] for y in range(8) for x in range(8))
                if tile not in tile_ids:
                    tile_ids[tile] = len(tiles)
                    tiles.append(tile)
                ids.append(tile_ids[tile])
                indices = [palette.index(v) for v in tile]
                packed = bytes((indices[i] << 4) | indices[i + 1] for i in range(0, 64, 2))
                if packed not in packed_ids:
                    packed_ids[packed] = len(packed_tiles)
                    packed_tiles.append(packed)
                pids.append(packed_ids[packed])
        maps.append(ids)
        packed_maps.append(pids)
        decoded = bytearray()
        for y in range(224):
            for x in range(240):
                tile = packed_tiles[pids[(y // 8) * 30 + x // 8]]
                value = tile[(y % 8) * 4 + (x % 8) // 2]
                decoded.append(palette[(value >> 4) if x % 2 == 0 else (value & 15)])
        assert bytes(decoded) == rgb, '4bpp packing changed the source pixels'
        entries.append(dict(name=name, colors=len(palette), unique_tiles=len(set(ids)),
                            setup='B6CB' if kind is None else 'B957', result_kind=kind,
                            fight_status=status, sha256=hashlib.sha256(rgb).hexdigest()))

    def encode(ids):
        # Count (1..255), little-endian tile ID. No terminator: 840 cells.
        data = bytearray()
        i = 0
        while i < len(ids):
            count = 1
            while i + count < len(ids) and ids[i + count] == ids[i] and count < 255:
                count += 1
            data.extend(struct.pack('<BH', count, ids[i]))
            i += count
        check = []
        for i in range(0, len(data), 3):
            count, tile = struct.unpack_from('<BH', data, i)
            check.extend([tile] * count)
        assert check == ids
        return data

    # Compact original NES font for the match-selection menu.
    font_ids = []
    white = rgb_to_uzebox332(NES_RGB[0x30])
    for glyph in [255, *range(11, 37), *range(1, 11), None]:
        if glyph is None:
            rows = [0, 0x20, 0x30, 0x38, 0x30, 0x20, 0, 0]
        else:
            rows = [chr_rom[glyph * 16 + y] | chr_rom[glyph * 16 + y + 8] for y in range(8)]
        tile = bytes(white if row & (0x80 >> x) else 0 for row in rows for x in range(8))
        if tile not in tile_ids:
            tile_ids[tile] = len(tiles)
            tiles.append(tile)
        font_ids.append(tile_ids[tile])

    encoded = [encode(ids) for ids in maps]
    offsets, map_bytes = [], bytearray()
    for data in encoded:
        offsets.append(len(map_bytes))
        map_bytes.extend(data)
    def array(name, ctype, values):
        return f'const {ctype} {name}[] PROGMEM = {{\n' + ',\n'.join(','.join(str(v) for v in values[i:i + 24]) for i in range(0, len(values), 24)) + '\n};\n'
    header = '#pragma once\n#include <avr/pgmspace.h>\n#define SCREEN_SCENE_COUNT 6\n'
    header += array('screen_tiles', 'uint8_t', list(b''.join(tiles)))
    header += array('screen_maps', 'uint8_t', list(map_bytes))
    header += array('screen_offsets', 'uint16_t', offsets)
    header += array('screen_font', 'uint16_t', font_ids)
    (out / 'screen_assets.h').write_text(header)
    # Renderer-independent 4bpp payload for the planned shared RAM-tile mode.
    packed = b''.join(packed_tiles)
    pmap = b''.join(encode(ids) for ids in packed_maps)
    (out / 'screen_tiles_4bpp.bin').write_bytes(packed)
    (out / 'screen_maps_4bpp.bin').write_bytes(pmap)
    (out / 'screen_palettes.bin').write_bytes(bytes(v for pal in palettes for v in pal))
    report = dict(rom_sha256=hashlib.sha256(rom).hexdigest(), width=240, height=224,
                  crop=[8, 8, 248, 232], scenes=entries,
                  flash_tiles=len(tiles), flash_tile_bytes=len(tiles) * 64,
                  flash_map_bytes=len(map_bytes), flash_offsets_bytes=12, flash_font_map_bytes=len(font_ids) * 2,
                  packed_tiles=len(packed_tiles), packed_tile_bytes=len(packed),
                  packed_map_bytes=len(pmap), packed_palette_bytes=96,
                  scope='Static seeded title/result preview; match-selection font included; no music, result progression, or fight integration.')
    (out / 'assets.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k not in ('scenes', 'rom_sha256')}, indent=2))


if __name__ == '__main__':
    main()

