#!/usr/bin/env python3
"""Resolve POSC MMC2 bank candidates to dual pixel rows using an original NES ROM.

Input POSC record (6 bytes):
    X, flags, FD bank, FE bank, tile, row
Output POSP record (6 bytes):
    X, flags, FD p0, FD p1, FE p0, FE p1

The two candidate rows keep the asset independent of incoming MMC2 latch state.
The runtime chooses FD or FE according to the appropriate low/high latch, then
applies the encoded post-fetch trigger for subsequent records.

No original CHR graphics are committed to the source package; users build POSP
from their own Rev-A ROM.
"""
from __future__ import annotations

import argparse
import struct
from dataclasses import dataclass
from pathlib import Path

import compile_spi_fight_latch_candidates as posc

PIXEL_MAGIC = b"POSP"
PIXEL_VERSION = 1
PF_PIXEL_CANDIDATES = 0x00000100
PF_HFLIP_PREAPPLIED = 0x00000200

INES_HEADER = 16
TRAINER_SIZE = 512
CHR_BANK_SIZE = 4096


def read_chr_rom(path: Path) -> bytes:
    data = path.read_bytes()
    if len(data) < INES_HEADER or data[:4] != b"NES\x1A":
        raise SystemExit(f"ERROR: {path} is not an iNES ROM")
    header = data[:INES_HEADER]
    mapper = (header[6] >> 4) | (header[7] & 0xF0)
    if mapper != 9:
        raise SystemExit(f"ERROR: expected MMC2 mapper 9, ROM header reports mapper {mapper}")
    trainer = TRAINER_SIZE if (header[6] & 0x04) else 0
    prg_size = header[4] * 16 * 1024
    chr_size = header[5] * 8 * 1024
    chr_start = INES_HEADER + trainer + prg_size
    chr_end = chr_start + chr_size
    if chr_size == 0 or len(data) < chr_end:
        raise SystemExit("ERROR: missing/truncated CHR ROM")
    chr_rom = data[chr_start:chr_end]
    if len(chr_rom) % CHR_BANK_SIZE:
        raise SystemExit("ERROR: CHR size is not divisible by 4 KiB MMC2 banks")
    return chr_rom


def reverse_bits(value: int) -> int:
    value = ((value & 0xF0) >> 4) | ((value & 0x0F) << 4)
    value = ((value & 0xCC) >> 2) | ((value & 0x33) << 2)
    value = ((value & 0xAA) >> 1) | ((value & 0x55) << 1)
    return value


def row_bytes(chr_rom: bytes, bank: int, tile: int, row: int, hflip: bool) -> tuple[int, int]:
    table_high = bool(tile & 1)
    # 8x16 addressing: bit 0 selects the PPU pattern-table half, then the
    # remaining even tile number selects the top tile; row 8..15 selects +1.
    tile_in_4k = (tile & 0xFE) + (row >> 3)
    row_in_tile = row & 7
    if not 0 <= bank < len(chr_rom) // CHR_BANK_SIZE:
        raise ValueError(f"CHR bank 0x{bank:02X} outside ROM")
    # The selected 4 KiB bank already represents one MMC2 pattern-table window,
    # so table_high changes the mapper register choice, not the offset in bank.
    offset = bank * CHR_BANK_SIZE + tile_in_4k * 16 + row_in_tile
    p0 = chr_rom[offset]
    p1 = chr_rom[offset + 8]
    if hflip:
        p0 = reverse_bits(p0)
        p1 = reverse_bits(p1)
    return p0, p1


def transform_stream(stream: bytes, chr_rom: bytes) -> bytes:
    out = bytearray()
    pos = 0
    lines = 0
    while lines < posc.VISIBLE_LINES:
        if pos >= len(stream):
            raise ValueError("truncated POSC stream")
        opcode = stream[pos]
        pos += 1
        out.append(opcode)
        if opcode & 0x80:
            lines += (opcode & 0x7F) + 1
            continue
        if not 1 <= opcode <= posc.NES_SPRITE_LIMIT:
            raise ValueError(f"invalid line opcode 0x{opcode:02X}")
        for _ in range(opcode):
            if pos + posc.RECORD_SIZE > len(stream):
                raise ValueError("truncated POSC record")
            x, flags, fd_bank, fe_bank, tile, row = posc.RECORD.unpack_from(stream, pos)
            pos += posc.RECORD_SIZE
            if flags & posc.RF_VISIBLE:
                hflip = bool(flags & posc.RF_HFLIP)
                fd0, fd1 = row_bytes(chr_rom, fd_bank, tile, row, hflip)
                fe0, fe1 = row_bytes(chr_rom, fe_bank, tile, row, hflip)
            else:
                # Trigger-only records do not draw; avoid embedding irrelevant
                # CHR bytes and make accidental rendering obvious.
                fd0 = fd1 = fe0 = fe1 = 0
            # Pixel rows are already in left-to-right display order.
            flags &= ~posc.RF_HFLIP
            out.extend(posc.RECORD.pack(x, flags, fd0, fd1, fe0, fe1))
        lines += 1
    if pos != len(stream):
        raise ValueError(f"{len(stream) - pos} trailing POSC bytes")
    if len(out) != len(stream):
        raise AssertionError("POSP stream changed size")
    return bytes(out)


def finalize(input_path: Path, rom_path: Path, output_path: Path) -> None:
    header, entries, data = posc.read_binary(input_path)
    chr_rom = read_chr_rom(rom_path)

    transformed: list[bytes] = []
    for entry in entries:
        transformed.append(transform_stream(posc.stream_for_entry(data, entry), chr_rom))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    flags = (header["flags"] & ~posc.FLAG_STRUCTURAL_CANDIDATES) | PF_PIXEL_CANDIDATES | PF_HFLIP_PREAPPLIED
    with output_path.open("wb") as handle:
        handle.write(
            posc.HEADER.pack(
                PIXEL_MAGIC,
                PIXEL_VERSION,
                posc.RECORD_SIZE,
                header["visible_lines"],
                header["crop_left"],
                header["crop_width"],
                header["state_count"],
                header["directory_offset"],
                header["streams_offset"],
                flags,
            )
        )
        for entry in entries:
            handle.write(
                posc.DIRECTORY_ENTRY.pack(
                    entry.state_id,
                    entry.chr_low_fe,
                    entry.chr_high_fe,
                    entry.stream_offset,
                    entry.stream_size,
                    entry.encoded_records,
                    entry.max_records,
                    entry.nonblank_lines,
                    0,
                )
            )
        for stream in transformed:
            handle.write(stream)

    if output_path.stat().st_size != input_path.stat().st_size:
        raise AssertionError("POSP file size changed from POSC")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path, help="original mapper-9 Punch-Out Rev-A iNES ROM")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/spi/fight_scanlines_latch_candidates.posc"),
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("build/fight_scanlines_latch_pixels.posp"),
    )
    args = parser.parse_args()
    finalize(args.input, args.rom, args.out)
    print(args.out)
    print(f"bytes: {args.out.stat().st_size}")


if __name__ == "__main__":
    main()
