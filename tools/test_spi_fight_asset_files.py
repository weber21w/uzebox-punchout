#!/usr/bin/env python3
"""Validate generated pixel files and execute their shapes in the v108 model."""
import argparse
import json
from pathlib import Path

import compile_spi_fight_literal_spans as p
from generate_spi_span_harness import generate
from test_spi_span_harness import execute
from extract_palette_profiles import NES_RGB, rgb_to_uzebox332


def read(path, kind):
    data = path.read_bytes()
    magic, version, record, height, crop, width, count, directory, start, flags = p.HEADER.unpack_from(data)
    assert (magic, version, record, height, crop, width) == (b"POLS", 1, 0, 224, 8, 240)
    assert flags == kind | p.FLAG_PIXEL_TRIMMED | p.FLAG_OVERLAPS_MERGED | p.FLAG_NES_FIRST8_ALREADY_APPLIED
    assert directory == p.HEADER.size and start == directory + count * p.DIRECTORY_ENTRY.size
    result = {}
    cursor = start
    for index in range(count):
        sid, low, high, offset, size, pixels, spans, line_bytes, reserved = p.DIRECTORY_ENTRY.unpack_from(
            data, directory + index * p.DIRECTORY_ENTRY.size)
        assert sid not in result and reserved == 0 and offset == cursor
        assert 0 <= low <= 31 and 0 <= high <= 31
        cursor += size
        assert cursor <= len(data)
        lines = p.decode_line_stream(data[offset:cursor])
        assert sum(s.length for line in lines for s, _ in line) == pixels
        assert max(map(len, lines)) == spans <= 3
        assert max(1 + sum(2 + s.length for s, _ in line) for line in lines) == line_bytes <= 67
        for line in lines:
            assert sum(s.length for s, _ in line) <= 64
            assert all(a.end < b.x for (a, _), (b, _) in zip(line, line[1:]))
        result[sid] = lines
    assert cursor == len(data)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("build/fight-assets"))
    args = parser.parse_args()
    shapes = set()
    profiles = []
    total = 0
    for manifest in sorted(args.root.glob("*/manifest.json")):
        directory = manifest.parent
        report = json.loads(manifest.read_text())
        assert report["geometry_80_82"] == [8, 1, 255]
        tokens = read(directory / "fight.tokens.pols", p.FLAG_LITERAL_PALETTE_TOKENS)
        direct = read(directory / "fight.dac.pols", p.FLAG_LITERAL_DIRECT_DAC)
        assert set(tokens) == set(direct) == set(report["state_ids"])
        palette = (directory / "palette.dac.bin").read_bytes()
        assert len(palette) == 32
        assert palette == bytes(rgb_to_uzebox332(NES_RGB[c]) for c in
                                (directory / "palette.nes.bin").read_bytes()), 'Rebuild assets: obsolete DAC layout'
        tiles = (directory / "background.dac.tiles").read_bytes()
        tile_map = (directory / "background.map").read_bytes()
        assert len(tiles) == report["background_tile_bytes"] and len(tiles) % 64 == 0
        assert len(tile_map) == 840 and max(tile_map) < len(tiles) // 64
        for sid, lines in tokens.items():
            for token_line, dac_line in zip(lines, direct[sid]):
                assert [s for s, _ in token_line] == [s for s, _ in dac_line]
                for (_, token_bytes), (_, dac_bytes) in zip(token_line, dac_line):
                    assert max(token_bytes) < 32
                    assert bytes(palette[t] for t in token_bytes) == dac_bytes
                shapes.add(tuple((s.x, s.length) for s, _ in token_line))
        total += len(tokens)
        profiles.append({"opponent": report["opponent"], "states": len(tokens),
                         "max_scanline_bytes": report["max_scanline_bytes"],
                         "dac_asset_bytes": report["dac_asset_bytes"]})
    assert profiles, "no generated assets found"
    worst = 0
    for shape in sorted(shapes):
        worst = max(worst, execute(generate(shape), shape))
    result = {"profiles": profiles, "states": total, "scanlines": total * 224,
              "unique_shapes": len(shapes), "worst_specialized_67_byte_body_clocks": worst,
              "wrapper_clocks_remaining": 1820 - worst,
              "scope": "offline asset bytes and shape-specialized instruction model; no runtime dispatcher"}
    (args.root / "validation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"PASS: {len(profiles)} profiles / {total} states / {total * 224} pixel-bearing scanlines")
    print("PASS: final POLS directories, palette-token/DAC equivalence, tile maps and buffer limits")
    print(f"PASS: {len(shapes)} actual asset shapes at six clocks/pixel with 67-byte SPI stress; {1820 - worst} wrapper clocks remain")


if __name__ == "__main__":
    main()
