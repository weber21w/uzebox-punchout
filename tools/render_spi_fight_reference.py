#!/usr/bin/env python3
"""Render a ROM-free structural coverage preview from a POSL scanline stream.

This is a compositor/parser reference, not a graphics preview.  Each emitted
sprite row is drawn as an 8-pixel horizontal span, clipped from the NES source
x=8..247 to a 240-pixel output.  Earlier OAM records own overlapping coverage,
matching NES sprite priority.  The output makes first-eight, crop, and stream
ordering bugs visible without requiring original CHR-ROM pixels.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from compile_spi_fight_scanlines import (
    CROP_LEFT,
    CROP_WIDTH,
    decode_line_stream,
    read_binary,
    stream_for_entry,
)


def color_for(attr: int, tile: int, row: int) -> tuple[int, int, int]:
    # Deterministic diagnostic colors only; deliberately not an NES palette.
    palette = attr & 0x03
    base = (tile * 37 + row * 19) & 0xFF
    return (
        48 + ((base + palette * 43) % 176),
        48 + ((base * 3 + palette * 29) % 176),
        48 + ((base * 5 + palette * 61) % 176),
    )


def write_ppm(path: Path, pixels: list[list[tuple[int, int, int]]]) -> None:
    height = len(pixels)
    width = len(pixels[0]) if height else 0
    with path.open("wb") as handle:
        handle.write(f"P6\n{width} {height}\n255\n".encode("ascii"))
        for line in pixels:
            for rgb in line:
                handle.write(bytes(rgb))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "input",
        nargs="?",
        type=Path,
        default=Path("data/spi/fight_scanlines_structural.posl"),
    )
    parser.add_argument("--state", type=int, default=10)
    parser.add_argument("--out", type=Path, default=Path("build/spi_state_coverage.ppm"))
    args = parser.parse_args()

    header, entries, data = read_binary(args.input)
    by_id = {entry.state_id: entry for entry in entries}
    if args.state not in by_id:
        raise SystemExit(f"unknown OAM state {args.state}")
    entry = by_id[args.state]
    lines = decode_line_stream(stream_for_entry(data, entry))

    bg = (24, 24, 24)
    pixels = [[bg for _ in range(CROP_WIDTH)] for _ in range(header["visible_lines"])]
    owner = [[False for _ in range(CROP_WIDTH)] for _ in range(header["visible_lines"])]

    for y, records in enumerate(lines):
        for record in records:
            rgb = color_for(record.attr, record.tile, record.row)
            for sx in range(record.x, record.x + 8):
                dx = sx - CROP_LEFT
                if not 0 <= dx < CROP_WIDTH or owner[y][dx]:
                    continue
                owner[y][dx] = True
                pixels[y][dx] = rgb

    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_ppm(args.out, pixels)
    print(f"state: {args.state}")
    print(f"records: {entry.emitted_records}")
    print(args.out)


if __name__ == "__main__":
    main()
