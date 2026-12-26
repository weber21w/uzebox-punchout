#!/usr/bin/env python3
"""Extract NES CHR-ROM tiles into mapper-sized PNG contact sheets.

Punch-Out!! uses mapper 9 (MMC2), whose CHR registers select four independent
4 KiB banks.  This tool therefore reports and renders CHR in 4 KiB units rather
than only the 8 KiB units recorded by the iNES header.

The output is intended for private conversion analysis.  It does not modify or
embed ROM graphics in the source tree.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

try:
    from PIL import Image, ImageDraw, ImageFont
except ModuleNotFoundError as exc:
    raise SystemExit("ERROR: Pillow is required (python3 -m pip install Pillow)") from exc

INES_HEADER_SIZE = 16
TRAINER_SIZE = 512
CHR_BANK_SIZE = 4096
TILE_BYTES = 16
TILE_WIDTH = 8
TILE_HEIGHT = 8
TILES_PER_BANK = CHR_BANK_SIZE // TILE_BYTES
TILE_COLUMNS = 16
TILE_ROWS = TILES_PER_BANK // TILE_COLUMNS

# Neutral four-level palette.  Runtime NES palette-RAM extraction is a separate
# task; these values expose the 2-bpp tile shapes without claiming final colors.
GRAY_PALETTE = (
    (0, 0, 0, 0),
    (85, 85, 85, 255),
    (170, 170, 170, 255),
    (255, 255, 255, 255),
)


@dataclass(frozen=True)
class InesImage:
    header: bytes
    prg: bytes
    chr_rom: bytes

    @property
    def mapper(self) -> int:
        return (self.header[6] >> 4) | (self.header[7] & 0xF0)


@dataclass(frozen=True)
class TileRecord:
    bank: int
    tile: int
    chr_offset: int
    digest: str
    unique_id: int
    blank: bool


def read_ines(path: Path) -> InesImage:
    data = path.read_bytes()
    if len(data) < INES_HEADER_SIZE or data[:4] != b"NES\x1a":
        raise SystemExit(f"ERROR: {path} is not an iNES ROM")

    header = data[:INES_HEADER_SIZE]
    trainer_size = TRAINER_SIZE if (header[6] & 0x04) else 0
    prg_size = header[4] * 16 * 1024
    chr_size = header[5] * 8 * 1024
    prg_start = INES_HEADER_SIZE + trainer_size
    chr_start = prg_start + prg_size
    end = chr_start + chr_size
    if len(data) < end:
        raise SystemExit(
            f"ERROR: truncated ROM: header requires {end} bytes, file has {len(data)}"
        )

    return InesImage(header=header, prg=data[prg_start:chr_start], chr_rom=data[chr_start:end])


def decode_tile(tile_bytes: bytes) -> tuple[int, ...]:
    if len(tile_bytes) != TILE_BYTES:
        raise ValueError(f"tile must be {TILE_BYTES} bytes")

    pixels: list[int] = []
    for y in range(TILE_HEIGHT):
        plane0 = tile_bytes[y]
        plane1 = tile_bytes[y + TILE_HEIGHT]
        for x in range(TILE_WIDTH):
            bit = 7 - x
            pixels.append(((plane1 >> bit) & 1) << 1 | ((plane0 >> bit) & 1))
    return tuple(pixels)


def render_tile(tile_bytes: bytes, scale: int) -> Image.Image:
    pixels = decode_tile(tile_bytes)
    image = Image.new("RGBA", (TILE_WIDTH, TILE_HEIGHT))
    image.putdata([GRAY_PALETTE[pixel] for pixel in pixels])
    if scale != 1:
        image = image.resize(
            (TILE_WIDTH * scale, TILE_HEIGHT * scale),
            resample=Image.Resampling.NEAREST,
        )
    return image


def render_bank(bank_data: bytes, bank_id: int, scale: int, labels: bool) -> Image.Image:
    if len(bank_data) != CHR_BANK_SIZE:
        raise ValueError(f"CHR bank {bank_id} is not {CHR_BANK_SIZE} bytes")

    tile_px = TILE_WIDTH * scale
    header_px = 18 if labels else 0
    image = Image.new(
        "RGBA",
        (TILE_COLUMNS * tile_px, header_px + TILE_ROWS * tile_px),
        (24, 24, 24, 255),
    )
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    if labels:
        draw.text((3, 3), f"MMC2 CHR 4K BANK {bank_id:02X}", fill=(255, 255, 255, 255), font=font)

    for tile_id in range(TILES_PER_BANK):
        start = tile_id * TILE_BYTES
        tile = render_tile(bank_data[start:start + TILE_BYTES], scale)
        x = (tile_id % TILE_COLUMNS) * tile_px
        y = header_px + (tile_id // TILE_COLUMNS) * tile_px
        image.alpha_composite(tile, (x, y))
    return image


def iter_banks(chr_rom: bytes) -> Iterable[tuple[int, bytes]]:
    if len(chr_rom) % CHR_BANK_SIZE:
        raise SystemExit(
            f"ERROR: CHR size {len(chr_rom)} is not divisible by MMC2 4 KiB bank size"
        )
    for bank_id in range(len(chr_rom) // CHR_BANK_SIZE):
        start = bank_id * CHR_BANK_SIZE
        yield bank_id, chr_rom[start:start + CHR_BANK_SIZE]


def write_manifest(chr_rom: bytes, path: Path) -> tuple[list[TileRecord], int]:
    unique: dict[bytes, int] = {}
    records: list[TileRecord] = []

    for bank_id, bank in iter_banks(chr_rom):
        for tile_id in range(TILES_PER_BANK):
            start = tile_id * TILE_BYTES
            tile = bank[start:start + TILE_BYTES]
            unique_id = unique.setdefault(tile, len(unique))
            records.append(
                TileRecord(
                    bank=bank_id,
                    tile=tile_id,
                    chr_offset=bank_id * CHR_BANK_SIZE + start,
                    digest=hashlib.sha1(tile).hexdigest()[:12],
                    unique_id=unique_id,
                    blank=all(value == 0 for value in tile),
                )
            )

    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("chr_4k_bank", "tile", "chr_offset", "sha1_12", "unique_id", "blank"))
        for record in records:
            writer.writerow(
                (
                    f"0x{record.bank:02X}",
                    f"0x{record.tile:02X}",
                    f"0x{record.chr_offset:05X}",
                    record.digest,
                    record.unique_id,
                    int(record.blank),
                )
            )

    return records, len(unique)


def write_montage(bank_images: list[Image.Image], path: Path, columns: int) -> None:
    if not bank_images:
        raise ValueError("no bank images")
    columns = max(1, columns)
    rows = (len(bank_images) + columns - 1) // columns
    cell_w = max(image.width for image in bank_images)
    cell_h = max(image.height for image in bank_images)
    montage = Image.new("RGBA", (columns * cell_w, rows * cell_h), (48, 48, 48, 255))
    for index, image in enumerate(bank_images):
        x = (index % columns) * cell_w
        y = (index // columns) * cell_h
        montage.alpha_composite(image, (x, y))
    montage.save(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--scale", type=int, default=2, choices=range(1, 9))
    parser.add_argument("--columns", type=int, default=4)
    parser.add_argument("--no-labels", action="store_true")
    args = parser.parse_args()

    image = read_ines(args.rom)
    if not image.chr_rom:
        raise SystemExit("ERROR: ROM has CHR RAM, not extractable CHR ROM")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    bank_images: list[Image.Image] = []
    blank_counts: list[int] = []

    for bank_id, bank in iter_banks(image.chr_rom):
        bank_image = render_bank(bank, bank_id, args.scale, not args.no_labels)
        bank_path = args.out_dir / f"chr_4k_bank_{bank_id:02X}.png"
        bank_image.save(bank_path)
        bank_images.append(bank_image)
        blank_counts.append(
            sum(
                1
                for tile_id in range(TILES_PER_BANK)
                if not any(bank[tile_id * TILE_BYTES:(tile_id + 1) * TILE_BYTES])
            )
        )

    montage_path = args.out_dir / "chr_all_4k_banks.png"
    write_montage(bank_images, montage_path, args.columns)
    records, unique_count = write_manifest(image.chr_rom, args.out_dir / "chr_tile_manifest.csv")

    summary_path = args.out_dir / "chr_summary.txt"
    duplicate_count = len(records) - unique_count
    with summary_path.open("w", encoding="utf-8") as handle:
        handle.write(f"ROM: {args.rom.name}\n")
        handle.write(f"Mapper: {image.mapper}\n")
        handle.write(f"CHR bytes: {len(image.chr_rom)}\n")
        handle.write(f"MMC2 4 KiB banks: {len(bank_images)}\n")
        handle.write(f"Tiles: {len(records)}\n")
        handle.write(f"Unique 16-byte tile patterns: {unique_count}\n")
        handle.write(f"Duplicate tile instances: {duplicate_count}\n")
        handle.write(f"Blank tile instances: {sum(blank_counts)}\n")
        handle.write("\nBlank tiles by 4 KiB bank:\n")
        for bank_id, count in enumerate(blank_counts):
            handle.write(f"  {bank_id:02X}: {count}\n")

    print(f"mapper: {image.mapper}")
    print(f"CHR: {len(image.chr_rom)} bytes")
    print(f"4 KiB banks: {len(bank_images)}")
    print(f"tiles: {len(records)} ({unique_count} unique)")
    print(montage_path)
    print(args.out_dir / "chr_tile_manifest.csv")
    print(summary_path)


if __name__ == "__main__":
    main()
