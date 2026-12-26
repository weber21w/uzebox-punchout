#!/usr/bin/env python3
"""Compile recovered Punch-Out fight OAM states into SPI scanline streams.

This pass deliberately emits a *structural* four-byte record rather than CHR
pixel bytes because the source tree does not embed copyrighted CHR-ROM data.
The stream shape and byte count match the intended runtime record width, so it
can be used to validate NES first-eight evaluation, cropping, parser behavior,
SPI bandwidth, and external-RAM capacity before CHR rows are substituted.

NES sprite evaluation is performed across OAM entries 0..63.  Punch-Out keeps
three MMC2 latch-control sprites at OAM 0..2; they can consume one of the eight
hardware sprite slots even though they are not emitted as visible records.
Filtering those entries before sprite evaluation is incorrect.

Structural record (4 bytes):
    byte 0  source NES X
    byte 1  raw NES attribute byte
    byte 2  NES 8x16 sprite tile selector
    byte 3  resolved 0..15 sprite row after vertical flip

Runtime pixel record will retain the same four-byte width, replacing tile/row
with two already-resolved 2-bpp plane bytes (and normalizing X/flags as useful).
"""
from __future__ import annotations

import argparse
import csv
import struct
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

MAGIC = b"POSL"
VERSION = 1
VISIBLE_LINES = 224
CROP_LEFT = 8
CROP_WIDTH = 240
CROP_RIGHT = CROP_LEFT + CROP_WIDTH
SPRITE_HEIGHT = 16
NES_SPRITE_LIMIT = 8
LATCH_SPRITE_COUNT = 3
RECORD_SIZE = 4

FLAG_STRUCTURAL_RECORDS = 0x00000001
FLAG_ALL64_OAM_EVALUATION = 0x00000002

HEADER = struct.Struct("<4sBBBBHHIII")
DIRECTORY_ENTRY = struct.Struct("<HBBIHHBBH")
RECORD = struct.Struct("<BBBB")


@dataclass(frozen=True)
class StructuralRecord:
    x: int
    attr: int
    tile: int
    row: int
    oam_index: int = -1

    def packed(self) -> bytes:
        return RECORD.pack(self.x, self.attr, self.tile, self.row)


@dataclass
class CompiledState:
    state_id: int
    chr_low_fe: int
    chr_high_fe: int
    lines: list[tuple[StructuralRecord, ...]]
    selected_slots: list[tuple[int, ...]]
    stream: bytes = b""

    @property
    def emitted_records(self) -> int:
        return sum(len(line) for line in self.lines)

    @property
    def max_records(self) -> int:
        return max((len(line) for line in self.lines), default=0)

    @property
    def nonblank_lines(self) -> int:
        return sum(bool(line) for line in self.lines)


@dataclass(frozen=True)
class BinaryDirectoryEntry:
    state_id: int
    chr_low_fe: int
    chr_high_fe: int
    stream_offset: int
    stream_size: int
    emitted_records: int
    max_records: int
    nonblank_lines: int


def parse_oam(hex_text: str) -> bytes:
    data = bytes.fromhex(hex_text)
    if len(data) != 256:
        raise ValueError(f"expected 256 OAM bytes, got {len(data)}")
    return data


def sprite_top(oam: bytes, index: int) -> int:
    return (oam[index * 4] + 1) & 0xFF


def sprite_in_scanline(oam: bytes, index: int, scanline: int,
                       sprite_height: int = SPRITE_HEIGHT) -> bool:
    if sprite_height not in (8, 16):
        raise ValueError("NES sprite height must be 8 or 16")
    top = sprite_top(oam, index)
    return top < 240 and top <= scanline < top + sprite_height


def evaluate_first_eight(oam: bytes, scanline: int,
                         sprite_height: int = SPRITE_HEIGHT) -> tuple[int, ...]:
    """Return NES OAM indices selected by hardware evaluation for one line."""
    selected: list[int] = []
    for index in range(64):
        if sprite_in_scanline(oam, index, scanline, sprite_height):
            selected.append(index)
            if len(selected) == NES_SPRITE_LIMIT:
                break
    return tuple(selected)


def intersects_horizontal_crop(x: int) -> bool:
    # NES sprites do not wrap horizontally.  A sprite spans x..x+7.
    return x < CROP_RIGHT and x + 8 > CROP_LEFT


def structural_line(oam: bytes, scanline: int) -> tuple[tuple[int, ...], tuple[StructuralRecord, ...]]:
    """Evaluate all 64 OAM entries first, then remove hardware-only/cropped rows."""
    selected = evaluate_first_eight(oam, scanline)
    records: list[StructuralRecord] = []
    for index in selected:
        if index < LATCH_SPRITE_COUNT:
            continue
        base = index * 4
        x = oam[base + 3]
        if not intersects_horizontal_crop(x):
            continue
        attr = oam[base + 2]
        row = scanline - sprite_top(oam, index)
        if attr & 0x80:
            row = (SPRITE_HEIGHT - 1) - row
        records.append(
            StructuralRecord(
                x=x,
                attr=attr,
                tile=oam[base + 1],
                row=row,
                oam_index=index,
            )
        )
    return selected, tuple(records)


def encode_line_stream(lines: list[tuple[StructuralRecord, ...]]) -> bytes:
    if len(lines) != VISIBLE_LINES:
        raise ValueError(f"expected {VISIBLE_LINES} lines, got {len(lines)}")
    out = bytearray()
    line = 0
    while line < VISIBLE_LINES:
        records = lines[line]
        if not records:
            run = 1
            while (
                line + run < VISIBLE_LINES
                and not lines[line + run]
                and run < 128
            ):
                run += 1
            out.append(0x80 | (run - 1))
            line += run
            continue

        if len(records) > NES_SPRITE_LIMIT:
            raise ValueError(f"line {line} has {len(records)} records")
        out.append(len(records))
        for record in records:
            out.extend(record.packed())
        line += 1
    return bytes(out)


def decode_line_stream(stream: bytes) -> list[tuple[StructuralRecord, ...]]:
    lines: list[tuple[StructuralRecord, ...]] = []
    pos = 0
    while len(lines) < VISIBLE_LINES:
        if pos >= len(stream):
            raise ValueError("truncated line stream")
        opcode = stream[pos]
        pos += 1
        if opcode & 0x80:
            run = (opcode & 0x7F) + 1
            if len(lines) + run > VISIBLE_LINES:
                raise ValueError("blank run overruns visible lines")
            lines.extend([tuple()] * run)
            continue
        if not 1 <= opcode <= NES_SPRITE_LIMIT:
            raise ValueError(f"invalid line opcode 0x{opcode:02X}")
        records: list[StructuralRecord] = []
        for _ in range(opcode):
            if pos + RECORD_SIZE > len(stream):
                raise ValueError("truncated structural record")
            x, attr, tile, row = RECORD.unpack_from(stream, pos)
            pos += RECORD_SIZE
            records.append(StructuralRecord(x, attr, tile, row))
        lines.append(tuple(records))
    if pos != len(stream):
        raise ValueError(f"{len(stream) - pos} trailing bytes after scanline 223")
    return lines


def compile_states(states_csv: Path) -> list[CompiledState]:
    result: list[CompiledState] = []
    with states_csv.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            oam = parse_oam(row["oam_hex"])
            selected_slots: list[tuple[int, ...]] = []
            lines: list[tuple[StructuralRecord, ...]] = []
            for scanline in range(VISIBLE_LINES):
                selected, records = structural_line(oam, scanline)
                selected_slots.append(selected)
                lines.append(records)
            state = CompiledState(
                state_id=int(row["oam_state_id"], 0),
                chr_low_fe=int(row["chr_low_fe_bank_mmc2"], 0),
                chr_high_fe=int(row["chr_high_fe_bank_mmc2"], 0),
                lines=lines,
                selected_slots=selected_slots,
            )
            state.stream = encode_line_stream(lines)
            result.append(state)
    return result


def write_binary(states: list[CompiledState], path: Path) -> list[BinaryDirectoryEntry]:
    path.parent.mkdir(parents=True, exist_ok=True)
    directory_offset = HEADER.size
    streams_offset = directory_offset + DIRECTORY_ENTRY.size * len(states)
    stream_offset = streams_offset
    entries: list[BinaryDirectoryEntry] = []
    for state in states:
        if len(state.stream) > 0xFFFF:
            raise ValueError(f"state {state.state_id} stream exceeds 65535 bytes")
        if state.emitted_records > 0xFFFF:
            raise ValueError(f"state {state.state_id} record count exceeds 65535")
        entry = BinaryDirectoryEntry(
            state_id=state.state_id,
            chr_low_fe=state.chr_low_fe,
            chr_high_fe=state.chr_high_fe,
            stream_offset=stream_offset,
            stream_size=len(state.stream),
            emitted_records=state.emitted_records,
            max_records=state.max_records,
            nonblank_lines=state.nonblank_lines,
        )
        entries.append(entry)
        stream_offset += len(state.stream)

    with path.open("wb") as handle:
        handle.write(
            HEADER.pack(
                MAGIC,
                VERSION,
                RECORD_SIZE,
                VISIBLE_LINES,
                CROP_LEFT,
                CROP_WIDTH,
                len(states),
                directory_offset,
                streams_offset,
                FLAG_STRUCTURAL_RECORDS | FLAG_ALL64_OAM_EVALUATION,
            )
        )
        for entry in entries:
            handle.write(
                DIRECTORY_ENTRY.pack(
                    entry.state_id,
                    entry.chr_low_fe,
                    entry.chr_high_fe,
                    entry.stream_offset,
                    entry.stream_size,
                    entry.emitted_records,
                    entry.max_records,
                    entry.nonblank_lines,
                    0,
                )
            )
        for state in states:
            handle.write(state.stream)
    return entries


def read_binary(path: Path) -> tuple[dict[str, int], list[BinaryDirectoryEntry], bytes]:
    data = path.read_bytes()
    if len(data) < HEADER.size:
        raise ValueError("truncated POSL header")
    (
        magic,
        version,
        record_size,
        visible_lines,
        crop_left,
        crop_width,
        state_count,
        directory_offset,
        streams_offset,
        flags,
    ) = HEADER.unpack_from(data, 0)
    if magic != MAGIC:
        raise ValueError(f"bad magic {magic!r}")
    if version != VERSION:
        raise ValueError(f"unsupported POSL version {version}")
    if record_size != RECORD_SIZE or visible_lines != VISIBLE_LINES:
        raise ValueError("incompatible record/scanline dimensions")
    entries: list[BinaryDirectoryEntry] = []
    pos = directory_offset
    for _ in range(state_count):
        if pos + DIRECTORY_ENTRY.size > len(data):
            raise ValueError("truncated POSL directory")
        fields = DIRECTORY_ENTRY.unpack_from(data, pos)
        pos += DIRECTORY_ENTRY.size
        entries.append(BinaryDirectoryEntry(*fields[:-1]))
    if pos != streams_offset:
        raise ValueError("directory size does not reach stream offset")
    header = {
        "version": version,
        "record_size": record_size,
        "visible_lines": visible_lines,
        "crop_left": crop_left,
        "crop_width": crop_width,
        "state_count": state_count,
        "directory_offset": directory_offset,
        "streams_offset": streams_offset,
        "flags": flags,
    }
    return header, entries, data


def stream_for_entry(data: bytes, entry: BinaryDirectoryEntry) -> bytes:
    end = entry.stream_offset + entry.stream_size
    if end > len(data):
        raise ValueError(f"state {entry.state_id} stream exceeds file")
    return data[entry.stream_offset:end]


def write_state_csv(states: list[CompiledState], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            (
                "oam_state_id",
                "chr_low_fe_bank",
                "chr_high_fe_bank",
                "stream_bytes",
                "emitted_records",
                "nonblank_lines",
                "max_emitted_records_per_line",
                "lines_hardware_selected_8",
                "lines_latch_sprite_consumed_slot",
            )
        )
        for state in states:
            writer.writerow(
                (
                    state.state_id,
                    f"0x{state.chr_low_fe:02X}",
                    f"0x{state.chr_high_fe:02X}",
                    len(state.stream),
                    state.emitted_records,
                    state.nonblank_lines,
                    state.max_records,
                    sum(len(x) == NES_SPRITE_LIMIT for x in state.selected_slots),
                    sum(any(i < LATCH_SPRITE_COUNT for i in x) for x in state.selected_slots),
                )
            )


def wrong_visible_indices(oam: bytes, scanline: int) -> tuple[int, ...]:
    """Old v103 approximation: incorrectly start evaluation at OAM index 3."""
    out: list[int] = []
    for index in range(LATCH_SPRITE_COUNT, 64):
        if sprite_in_scanline(oam, index, scanline):
            out.append(index)
            if len(out) == NES_SPRITE_LIMIT:
                break
    return tuple(out)


def audit_displacement(states_csv: Path) -> tuple[int, int]:
    changed = 0
    total = 0
    with states_csv.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            oam = parse_oam(row["oam_hex"])
            for scanline in range(VISIBLE_LINES):
                selected = evaluate_first_eight(oam, scanline)
                exact_visible = tuple(i for i in selected if i >= LATCH_SPRITE_COUNT)
                old_visible = wrong_visible_indices(oam, scanline)
                if exact_visible != old_visible:
                    changed += 1
                total += 1
    return changed, total


def write_summary(states: list[CompiledState], states_csv: Path, binary_path: Path, path: Path) -> None:
    emitted_hist = Counter()
    selected_hist = Counter()
    for state in states:
        for records, selected in zip(state.lines, state.selected_slots):
            emitted_hist[len(records)] += 1
            selected_hist[len(selected)] += 1
    displacement, line_total = audit_displacement(states_csv)
    total_records = sum(state.emitted_records for state in states)
    total_stream = sum(len(state.stream) for state in states)
    max_stream = max((len(state.stream) for state in states), default=0)
    max_records = max((state.max_records for state in states), default=0)
    file_size = binary_path.stat().st_size

    lines = [
        "Punch-Out SPI fight scanline structural compiler",
        "=================================================",
        "",
        f"OAM states compiled: {len(states)}",
        f"Visible scanlines per state: {VISIBLE_LINES}",
        f"NES horizontal source crop: x={CROP_LEFT}..{CROP_RIGHT - 1} -> {CROP_WIDTH} pixels",
        f"Hardware sprite evaluation: OAM 0..63, first {NES_SPRITE_LIMIT} in-range entries",
        f"MMC2 latch-control OAM entries: 0..{LATCH_SPRITE_COUNT - 1} (count toward first-eight, never emitted)",
        "",
        "Correctness correction from v103:",
        f"  state/scanline combinations changed by evaluating OAM 0..2 before filtering: {displacement} / {line_total}",
        "  This changes which visible sprite is eighth on those lines; it does not increase the eight-sprite hardware bound.",
        "",
        f"Total emitted structural records: {total_records}",
        f"Maximum emitted records on one line: {max_records}",
        f"Compressed sequential stream bytes: {total_stream}",
        f"Largest one-state stream: {max_stream} bytes",
        f"POSL file bytes including {DIRECTORY_ENTRY.size}-byte/state directory: {file_size}",
        "",
        "Hardware-selected slot occupancy across all state/lines:",
    ]
    for n in range(NES_SPRITE_LIMIT + 1):
        if selected_hist[n]:
            lines.append(f"  {n}: {selected_hist[n]}")
    lines += ["", "Emitted visible-record occupancy after latch filtering/crop:"]
    for n in range(NES_SPRITE_LIMIT + 1):
        if emitted_hist[n]:
            lines.append(f"  {n}: {emitted_hist[n]}")
    lines += [
        "",
        "Stream encoding:",
        "  0x01..0x08  record count for one nonblank scanline; followed by count * 4 bytes",
        "  0x80..0xFF  run of 1..128 blank scanlines",
        "",
        "Structural four-byte record:",
        "  source_x, raw_attr, tile, vertically-resolved_row",
        "",
        "Intended final raster four-byte record:",
        "  destination_x, palette/priority flags, 2bpp plane0 row, 2bpp plane1 row",
        "",
        "The structural form intentionally has the same record width as the final pixel form,",
        "so stream size and SPI byte-rate measurements remain representative without embedding",
        "the original ROM's CHR graphics in this source package.",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--states-csv",
        type=Path,
        default=Path("docs/live_fight_stream_oam_states.csv"),
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/spi/fight_scanlines_structural.posl"),
    )
    parser.add_argument(
        "--state-csv",
        type=Path,
        default=Path("docs/spi_fight_scanline_states.csv"),
    )
    parser.add_argument(
        "--summary",
        type=Path,
        default=Path("docs/spi_fight_scanlines_summary.txt"),
    )
    args = parser.parse_args()

    states = compile_states(args.states_csv)
    write_binary(states, args.out)
    write_state_csv(states, args.state_csv)
    write_summary(states, args.states_csv, args.out, args.summary)

    print(f"states: {len(states)}")
    print(f"records: {sum(x.emitted_records for x in states)}")
    print(f"stream bytes: {sum(len(x.stream) for x in states)}")
    print(f"binary bytes: {args.out.stat().st_size}")
    print(args.out)
    print(args.state_csv)
    print(args.summary)


if __name__ == "__main__":
    main()
