#!/usr/bin/env python3
"""Compile Punch-Out fight OAM states into MMC2 latch-aware SPI records.

This v105 format is a correctness bridge between the v104 structural stream and
final pixel-bearing records.  It keeps enough information to resolve either
MMC2 latch choice without assuming the incoming latch state of a scanline.

Each encoded record is six bytes and represents one *hardware sprite fetch* that
is either visible in the 240-pixel crop or changes an MMC2 latch:

    byte 0  source NES X
    byte 1  normalized flags (palette/priority/table/trigger/visible/hflip)
    byte 2  FD candidate 4 KiB CHR bank (structural form)
    byte 3  FE candidate 4 KiB CHR bank (structural form)
    byte 4  NES 8x16 sprite tile selector
    byte 5  vertically resolved 0..15 row

A ROM-backed finalizer can replace bytes 2..5 with:

    FD plane0, FD plane1, FE plane0, FE plane1

without changing stream size, offsets, or the raster bandwidth budget.

Important correctness details:
- all 64 OAM entries participate in first-eight sprite evaluation;
- invisible/cropped sprites are retained when their pattern fetch changes a
  latch, because that change affects later visible sprites;
- MMC2 uses read-then-flip ordering: the triggering tile row is read from the
  old bank, and the latch change applies only to subsequent pattern reads;
- MMC2's low pattern table triggers only on $0FD8/$0FE8, while the high table
  triggers on $1FD8-$1FDF/$1FE8-$1FEF.
"""
from __future__ import annotations

import argparse
import csv
import struct
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from compile_spi_fight_scanlines import (
    CROP_LEFT,
    CROP_RIGHT,
    CROP_WIDTH,
    NES_SPRITE_LIMIT,
    VISIBLE_LINES,
    evaluate_first_eight,
    parse_oam,
    sprite_top,
)

MAGIC = b"POSC"
VERSION = 1
RECORD_SIZE = 6
SPRITE_HEIGHT = 16
LOW_FD_BANK = 0x05
HIGH_FD_BANK = 0x00

# Same 24-byte header shape as the v104 POSL format.
HEADER = struct.Struct("<4sBBBBHHIII")
DIRECTORY_ENTRY = struct.Struct("<HBBIHHBBH")
RECORD = struct.Struct("<BBBBBB")

FLAG_STRUCTURAL_CANDIDATES = 0x00000001
FLAG_ALL64_OAM_EVALUATION = 0x00000002
FLAG_MMC2_READ_THEN_FLIP = 0x00000004
FLAG_CONTROL_FETCHES_RETAINED = 0x00000008
FLAG_LOW_EXACT_TRIGGER = 0x00000010

# Record flag byte.
RF_PALETTE_MASK = 0x03
RF_BG_PRIORITY = 0x04
RF_TABLE_HIGH = 0x08
RF_TRIGGER_SHIFT = 4
RF_TRIGGER_MASK = 0x30
RF_TRIGGER_NONE = 0
RF_TRIGGER_FD = 1
RF_TRIGGER_FE = 2
RF_VISIBLE = 0x40
RF_HFLIP = 0x80


@dataclass(frozen=True)
class CandidateRecord:
    x: int
    flags: int
    fd_bank: int
    fe_bank: int
    tile: int
    row: int
    oam_index: int = -1

    def packed(self) -> bytes:
        return RECORD.pack(
            self.x,
            self.flags,
            self.fd_bank,
            self.fe_bank,
            self.tile,
            self.row,
        )

    @property
    def visible(self) -> bool:
        return bool(self.flags & RF_VISIBLE)

    @property
    def table_high(self) -> bool:
        return bool(self.flags & RF_TABLE_HIGH)

    @property
    def trigger(self) -> int:
        return (self.flags & RF_TRIGGER_MASK) >> RF_TRIGGER_SHIFT


@dataclass
class CompiledState:
    state_id: int
    chr_low_fe: int
    chr_high_fe: int
    lines: list[tuple[CandidateRecord, ...]]
    selected_slots: list[tuple[int, ...]]
    stream: bytes = b""

    @property
    def encoded_records(self) -> int:
        return sum(len(line) for line in self.lines)

    @property
    def visible_records(self) -> int:
        return sum(sum(record.visible for record in line) for line in self.lines)

    @property
    def control_records(self) -> int:
        return self.encoded_records - self.visible_records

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
    encoded_records: int
    max_records: int
    nonblank_lines: int


def intersects_horizontal_crop(x: int) -> bool:
    return x < CROP_RIGHT and x + 8 > CROP_LEFT


def resolved_sprite_row(oam: bytes, index: int, scanline: int) -> int:
    base = index * 4
    row = scanline - sprite_top(oam, index)
    if oam[base + 2] & 0x80:
        row = (SPRITE_HEIGHT - 1) - row
    if not 0 <= row < SPRITE_HEIGHT:
        raise ValueError((index, scanline, row))
    return row


def sprite_plane1_address(tile: int, row: int) -> int:
    """Return the second pattern-byte address for an NES 8x16 sprite row."""
    table_base = 0x1000 if (tile & 1) else 0x0000
    tile_in_table = (tile & 0xFE) + (row >> 3)
    return table_base + tile_in_table * 16 + (row & 7) + 8


def mmc2_trigger_for_address(address: int) -> int:
    """Return RF_TRIGGER_* for an MMC2 pattern read address.

    MMC2 differs subtly from MMC4: in the low pattern table only the exact
    $0FD8/$0FE8 reads toggle the latch.  The high table reacts to all eight
    second-plane row addresses.
    """
    if address == 0x0FD8:
        return RF_TRIGGER_FD
    if address == 0x0FE8:
        return RF_TRIGGER_FE
    if 0x1FD8 <= address <= 0x1FDF:
        return RF_TRIGGER_FD
    if 0x1FE8 <= address <= 0x1FEF:
        return RF_TRIGGER_FE
    return RF_TRIGGER_NONE


def candidate_record(
    oam: bytes,
    index: int,
    scanline: int,
    low_fe_bank: int,
    high_fe_bank: int,
) -> CandidateRecord | None:
    base = index * 4
    x = oam[base + 3]
    tile = oam[base + 1]
    attr = oam[base + 2]
    row = resolved_sprite_row(oam, index, scanline)
    high = bool(tile & 1)
    trigger = mmc2_trigger_for_address(sprite_plane1_address(tile, row))
    visible = index >= 3 and intersects_horizontal_crop(x)

    # An inert, invisible selected sprite has already done its only important
    # job by consuming one of the NES's first eight slots.  That selection was
    # resolved at asset-build time, so no runtime record is needed for it.
    if not visible and trigger == RF_TRIGGER_NONE:
        return None

    flags = attr & RF_PALETTE_MASK
    if attr & 0x20:
        flags |= RF_BG_PRIORITY
    if high:
        flags |= RF_TABLE_HIGH
    flags |= (trigger << RF_TRIGGER_SHIFT) & RF_TRIGGER_MASK
    if visible:
        flags |= RF_VISIBLE
    if attr & 0x40:
        flags |= RF_HFLIP

    if high:
        fd_bank = HIGH_FD_BANK
        fe_bank = high_fe_bank
    else:
        fd_bank = LOW_FD_BANK
        fe_bank = low_fe_bank

    return CandidateRecord(x, flags, fd_bank, fe_bank, tile, row, index)


def compile_line(
    oam: bytes,
    scanline: int,
    low_fe_bank: int,
    high_fe_bank: int,
) -> tuple[tuple[int, ...], tuple[CandidateRecord, ...]]:
    selected = evaluate_first_eight(oam, scanline)
    records: list[CandidateRecord] = []
    for index in selected:
        record = candidate_record(oam, index, scanline, low_fe_bank, high_fe_bank)
        if record is not None:
            records.append(record)
    return selected, tuple(records)


def encode_line_stream(lines: list[tuple[CandidateRecord, ...]]) -> bytes:
    if len(lines) != VISIBLE_LINES:
        raise ValueError(f"expected {VISIBLE_LINES} lines, got {len(lines)}")
    out = bytearray()
    line = 0
    while line < VISIBLE_LINES:
        records = lines[line]
        if not records:
            run = 1
            while line + run < VISIBLE_LINES and not lines[line + run] and run < 128:
                run += 1
            out.append(0x80 | (run - 1))
            line += run
            continue
        if len(records) > NES_SPRITE_LIMIT:
            raise ValueError(f"line {line} has {len(records)} encoded records")
        out.append(len(records))
        for record in records:
            out.extend(record.packed())
        line += 1
    return bytes(out)


def decode_line_stream(stream: bytes) -> list[tuple[CandidateRecord, ...]]:
    lines: list[tuple[CandidateRecord, ...]] = []
    pos = 0
    while len(lines) < VISIBLE_LINES:
        if pos >= len(stream):
            raise ValueError("truncated candidate line stream")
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
        records: list[CandidateRecord] = []
        for _ in range(opcode):
            if pos + RECORD_SIZE > len(stream):
                raise ValueError("truncated candidate record")
            x, flags, fd, fe, tile, row = RECORD.unpack_from(stream, pos)
            pos += RECORD_SIZE
            records.append(CandidateRecord(x, flags, fd, fe, tile, row))
        lines.append(tuple(records))
    if pos != len(stream):
        raise ValueError(f"{len(stream) - pos} trailing bytes")
    return lines


def compile_states(states_csv: Path) -> list[CompiledState]:
    result: list[CompiledState] = []
    with states_csv.open(newline="", encoding="utf-8") as handle:
        for src in csv.DictReader(handle):
            oam = parse_oam(src["oam_hex"])
            low_fe = int(src["chr_low_fe_bank_mmc2"], 0)
            high_fe = int(src["chr_high_fe_bank_mmc2"], 0)
            lines: list[tuple[CandidateRecord, ...]] = []
            selected_slots: list[tuple[int, ...]] = []
            for scanline in range(VISIBLE_LINES):
                selected, records = compile_line(oam, scanline, low_fe, high_fe)
                selected_slots.append(selected)
                lines.append(records)
            state = CompiledState(
                state_id=int(src["oam_state_id"], 0),
                chr_low_fe=low_fe,
                chr_high_fe=high_fe,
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
    offset = streams_offset
    entries: list[BinaryDirectoryEntry] = []
    for state in states:
        entry = BinaryDirectoryEntry(
            state_id=state.state_id,
            chr_low_fe=state.chr_low_fe,
            chr_high_fe=state.chr_high_fe,
            stream_offset=offset,
            stream_size=len(state.stream),
            encoded_records=state.encoded_records,
            max_records=state.max_records,
            nonblank_lines=state.nonblank_lines,
        )
        if entry.stream_size > 0xFFFF or entry.encoded_records > 0xFFFF:
            raise ValueError(f"state {state.state_id} exceeds directory fields")
        entries.append(entry)
        offset += len(state.stream)

    flags = (
        FLAG_STRUCTURAL_CANDIDATES
        | FLAG_ALL64_OAM_EVALUATION
        | FLAG_MMC2_READ_THEN_FLIP
        | FLAG_CONTROL_FETCHES_RETAINED
        | FLAG_LOW_EXACT_TRIGGER
    )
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
                flags,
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
                    entry.encoded_records,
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
        raise ValueError("truncated POSC header")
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
    if version != VERSION or record_size != RECORD_SIZE:
        raise ValueError("unsupported POSC version/record size")
    entries: list[BinaryDirectoryEntry] = []
    pos = directory_offset
    for _ in range(state_count):
        if pos + DIRECTORY_ENTRY.size > len(data):
            raise ValueError("truncated POSC directory")
        fields = DIRECTORY_ENTRY.unpack_from(data, pos)
        pos += DIRECTORY_ENTRY.size
        entries.append(BinaryDirectoryEntry(*fields[:-1]))
    if pos != streams_offset:
        raise ValueError("directory does not reach stream offset")
    return (
        {
            "version": version,
            "record_size": record_size,
            "visible_lines": visible_lines,
            "crop_left": crop_left,
            "crop_width": crop_width,
            "state_count": state_count,
            "directory_offset": directory_offset,
            "streams_offset": streams_offset,
            "flags": flags,
        },
        entries,
        data,
    )


def stream_for_entry(data: bytes, entry: BinaryDirectoryEntry) -> bytes:
    end = entry.stream_offset + entry.stream_size
    if end > len(data):
        raise ValueError(f"state {entry.state_id} stream exceeds file")
    return data[entry.stream_offset:end]


def load_profile_state_sets(sequence_csv: Path) -> dict[str, set[int]]:
    profiles: dict[str, set[int]] = defaultdict(set)
    with sequence_csv.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            value = row.get("oam_state_id", "")
            if value:
                profiles[row["opponent"]].add(int(value, 0))
    # Reset state is common and must be available when entering a bout.
    for states in profiles.values():
        states.add(0)
    return profiles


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
                "encoded_records",
                "visible_records",
                "control_trigger_records",
                "nonblank_lines",
                "max_records_per_line",
            )
        )
        for state in states:
            writer.writerow(
                (
                    state.state_id,
                    f"0x{state.chr_low_fe:02X}",
                    f"0x{state.chr_high_fe:02X}",
                    len(state.stream),
                    state.encoded_records,
                    state.visible_records,
                    state.control_records,
                    state.nonblank_lines,
                    state.max_records,
                )
            )


def write_profile_csv(states: list[CompiledState], sequence_csv: Path, path: Path) -> None:
    by_id = {state.state_id: state for state in states}
    profile_sets = load_profile_state_sets(sequence_csv)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("opponent", "unique_states_plus_reset", "candidate_stream_bytes"))
        for opponent, ids in profile_sets.items():
            missing = sorted(ids - by_id.keys())
            if missing:
                raise ValueError(f"{opponent}: unknown OAM states {missing}")
            writer.writerow((opponent, len(ids), sum(len(by_id[i].stream) for i in ids)))


def write_summary(
    states: list[CompiledState],
    binary_path: Path,
    sequence_csv: Path,
    path: Path,
) -> None:
    encoded_hist = Counter()
    trigger_hist = Counter()
    for state in states:
        for line in state.lines:
            encoded_hist[len(line)] += 1
            for record in line:
                trigger_hist[record.trigger] += 1

    total_stream = sum(len(state.stream) for state in states)
    total_encoded = sum(state.encoded_records for state in states)
    total_visible = sum(state.visible_records for state in states)
    total_control = sum(state.control_records for state in states)
    max_records = max(state.max_records for state in states)
    max_line_bytes = 1 + max_records * RECORD_SIZE
    serial_clocks = max_line_bytes * 20
    visible_clocks = CROP_WIDTH * 6

    by_id = {state.state_id: state for state in states}
    profile_sets = load_profile_state_sets(sequence_csv)
    profile_rows = []
    for opponent, ids in profile_sets.items():
        profile_rows.append(
            (opponent, len(ids), sum(len(by_id[i].stream) for i in ids))
        )
    profile_rows.sort(key=lambda row: row[2], reverse=True)

    text = [
        "Punch-Out MMC2 latch-aware SPI candidate compiler (v105)",
        "=========================================================",
        "",
        f"OAM states compiled: {len(states)}",
        f"Visible scanlines/state: {VISIBLE_LINES}",
        f"Encoded fetch/control records: {total_encoded}",
        f"Visible records: {total_visible}",
        f"Invisible latch-control records retained: {total_control}",
        f"Compressed candidate stream bytes: {total_stream}",
        f"POSC file bytes including directory: {binary_path.stat().st_size}",
        "",
        "Record semantics:",
        "  6 bytes now: X, flags, FD-bank, FE-bank, tile, row",
        "  6 bytes final: X, flags, FD-p0, FD-p1, FE-p0, FE-p1",
        "  The ROM-backed finalizer therefore changes payload meaning, not size.",
        "",
        "MMC2 correctness represented in flags:",
        "  all-64 first-eight evaluation happens before filtering",
        "  invisible trigger fetches are retained",
        "  triggering read uses the old latch bank; latch changes afterward",
        "  low table triggers only at $0FD8/$0FE8",
        "  high table triggers at $1FD8-$1FDF/$1FE8-$1FEF",
        "",
        f"Maximum encoded records on one line: {max_records}",
        f"Worst candidate line: 1 + {max_records}*{RECORD_SIZE} = {max_line_bytes} bytes",
        f"At 20 clocks/SPI byte: {serial_clocks} clocks",
        f"240 pixels * 6 clocks/pixel: {visible_clocks} visible clocks",
        f"Serial utilization of visible interval: {serial_clocks / visible_clocks * 100:.1f}%",
        f"Two worst-case line buffers: {2 * max_line_bytes} SRAM bytes",
        "",
        "Encoded-record occupancy across all state/lines:",
    ]
    for count in range(NES_SPRITE_LIMIT + 1):
        if encoded_hist[count]:
            text.append(f"  {count}: {encoded_hist[count]}")
    text += [
        "",
        "Latch-trigger records:",
        f"  none: {trigger_hist[RF_TRIGGER_NONE]}",
        f"  FD:   {trigger_hist[RF_TRIGGER_FD]}",
        f"  FE:   {trigger_hist[RF_TRIGGER_FE]}",
        "",
        "Per-bout working sets (load only the selected opponent instead of all 489 states):",
    ]
    for opponent, count, size in profile_rows:
        text.append(f"  {opponent}: {count} states, {size} stream bytes")
    text += [
        "",
        "This 6-byte representation is the correctness/fallback format, not necessarily",
        "the final production format.  Once original fight-background latch effects are",
        "resolved, each record can collapse back to one chosen 2-bpp row (4 bytes total),",
        "recovering the v104 33-byte worst-line target.",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(text) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--states-csv",
        type=Path,
        default=Path("docs/live_fight_stream_oam_states.csv"),
    )
    parser.add_argument(
        "--sequence-csv",
        type=Path,
        default=Path("docs/live_fight_stream_oam_sequences.csv"),
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/spi/fight_scanlines_latch_candidates.posc"),
    )
    parser.add_argument(
        "--state-csv",
        type=Path,
        default=Path("docs/spi_fight_latch_candidate_states.csv"),
    )
    parser.add_argument(
        "--profile-csv",
        type=Path,
        default=Path("docs/spi_fight_latch_candidate_profiles.csv"),
    )
    parser.add_argument(
        "--summary",
        type=Path,
        default=Path("docs/spi_fight_latch_candidates_summary.txt"),
    )
    args = parser.parse_args()

    states = compile_states(args.states_csv)
    write_binary(states, args.out)
    write_state_csv(states, args.state_csv)
    write_profile_csv(states, args.sequence_csv, args.profile_csv)
    write_summary(states, args.out, args.sequence_csv, args.summary)

    print(f"states: {len(states)}")
    print(f"encoded records: {sum(s.encoded_records for s in states)}")
    print(f"visible records: {sum(s.visible_records for s in states)}")
    print(f"control records: {sum(s.control_records for s in states)}")
    print(f"stream bytes: {sum(len(s.stream) for s in states)}")
    print(f"binary bytes: {args.out.stat().st_size}")
    print(args.out)


if __name__ == "__main__":
    main()
