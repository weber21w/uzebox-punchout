#!/usr/bin/env python3
"""Collapse latch-aware POSC records to final 4-byte pixel rows.

The missing input is the NES fight background's *actual PPU fetch schedule*.
Punch-Out intentionally uses blank $FD/$FE background tiles (including offscreen
fetches) to drive MMC2.  Once those 34 logical background tile fetches per
scanline are extracted, this tool interleaves them with sprite fetches exactly:

    sprite fetches for line y
    -> 34 background pattern fetches for line y
    -> sprite fetches for line y+1

This ordering is latch-equivalent to the PPU's split 2-tile prefetch + 32-tile
visible fetch pipeline: no sprite pattern fetch occurs between those 34 logical
background fetches for the same rendered scanline.

Input background CSV columns:
    scanline,fetch_index,tile,fine_y,pattern_table
where fetch_index is 0..33 in logical left-to-right fetch order and
pattern_table is 0/1 or low/high.

Final four-byte record:
    source_x, palette/priority flags, plane0, plane1
Horizontal flip is applied offline.  Invisible latch-control records disappear
only *after* their latch transition has been simulated.
"""
from __future__ import annotations

import argparse
import csv
import struct
from dataclasses import dataclass
from pathlib import Path

import compile_spi_fight_latch_candidates as c
import finalize_spi_fight_pixels as pix

MAGIC = b"POSR"
VERSION = 1
RECORD_SIZE = 4
HEADER = struct.Struct("<4sBBBBHHIII")
DIRECTORY_ENTRY = c.DIRECTORY_ENTRY
RECORD = struct.Struct("<BBBB")

FLAG_RESOLVED_PIXELS = 0x00001000
FLAG_BACKGROUND_LATCH_SCHEDULE = 0x00002000
FLAG_HFLIP_PREAPPLIED = 0x00004000

# Final raster flags: palette 0..3 plus NES behind-background priority.
RR_PALETTE_MASK = 0x03
RR_BG_PRIORITY = 0x04

LATCH_FD = 0
LATCH_FE = 1


@dataclass(frozen=True)
class BgFetch:
    scanline: int
    fetch_index: int
    tile: int
    fine_y: int
    table_high: bool


@dataclass(frozen=True)
class ResolvedRecord:
    x: int
    flags: int
    p0: int
    p1: int

    def packed(self) -> bytes:
        return RECORD.pack(self.x, self.flags, self.p0, self.p1)


@dataclass
class ResolvedState:
    state_id: int
    chr_low_fe: int
    chr_high_fe: int
    lines: list[tuple[ResolvedRecord, ...]]
    stream: bytes
    final_low: int
    final_high: int

    @property
    def record_count(self) -> int:
        return sum(len(line) for line in self.lines)

    @property
    def max_records(self) -> int:
        return max((len(line) for line in self.lines), default=0)

    @property
    def nonblank_lines(self) -> int:
        return sum(bool(line) for line in self.lines)


def parse_pattern_table(value: str) -> bool:
    value = value.strip().lower()
    if value in ("0", "low", "left", "0000"):
        return False
    if value in ("1", "high", "right", "1000"):
        return True
    raise ValueError(f"invalid pattern_table {value!r}")


def load_background_schedule(path: Path) -> list[tuple[BgFetch, ...]]:
    rows: list[list[BgFetch]] = [[] for _ in range(c.VISIBLE_LINES)]
    with path.open(newline="", encoding="utf-8") as handle:
        for src in csv.DictReader(handle):
            y = int(src["scanline"], 0)
            fetch_index = int(src["fetch_index"], 0)
            tile = int(src["tile"], 0)
            fine_y = int(src["fine_y"], 0)
            high = parse_pattern_table(src["pattern_table"])
            if not 0 <= y < c.VISIBLE_LINES:
                raise ValueError(f"scanline {y} outside visible range")
            if not 0 <= fetch_index < 34:
                raise ValueError(f"fetch index {fetch_index} outside 0..33")
            if not 0 <= tile <= 0xFF or not 0 <= fine_y <= 7:
                raise ValueError("invalid tile/fine_y")
            rows[y].append(BgFetch(y, fetch_index, tile, fine_y, high))
    out: list[tuple[BgFetch, ...]] = []
    for y, line in enumerate(rows):
        line.sort(key=lambda item: item.fetch_index)
        if len(line) != 34 or [x.fetch_index for x in line] != list(range(34)):
            raise ValueError(f"scanline {y}: expected exactly fetch indexes 0..33")
        out.append(tuple(line))
    return out


def background_plane1_address(fetch: BgFetch) -> int:
    base = 0x1000 if fetch.table_high else 0
    return base + fetch.tile * 16 + fetch.fine_y + 8


def apply_trigger(low: int, high: int, table_high: bool, trigger: int) -> tuple[int, int]:
    if trigger == c.RF_TRIGGER_NONE:
        return low, high
    new_value = LATCH_FD if trigger == c.RF_TRIGGER_FD else LATCH_FE
    if table_high:
        high = new_value
    else:
        low = new_value
    return low, high


def apply_background_line(low: int, high: int, fetches: tuple[BgFetch, ...]) -> tuple[int, int]:
    for fetch in fetches:
        trigger = c.mmc2_trigger_for_address(background_plane1_address(fetch))
        low, high = apply_trigger(low, high, fetch.table_high, trigger)
    return low, high


def choose_pixels(
    record: c.CandidateRecord,
    chr_rom: bytes,
    low_latch: int,
    high_latch: int,
) -> tuple[int, int]:
    latch = high_latch if record.table_high else low_latch
    bank = record.fd_bank if latch == LATCH_FD else record.fe_bank
    return pix.row_bytes(
        chr_rom,
        bank,
        record.tile,
        record.row,
        bool(record.flags & c.RF_HFLIP),
    )


def resolve_state(
    state: c.CompiledState,
    chr_rom: bytes,
    background: list[tuple[BgFetch, ...]],
    initial_low: int,
    initial_high: int,
) -> ResolvedState:
    low = initial_low
    high = initial_high
    lines: list[tuple[ResolvedRecord, ...]] = []

    for y in range(c.VISIBLE_LINES):
        resolved: list[ResolvedRecord] = []
        for record in state.lines[y]:
            # Read from the old bank first.  Trigger changes only subsequent
            # pattern reads, matching MMC2 hardware ordering.
            p0, p1 = choose_pixels(record, chr_rom, low, high)
            if record.visible:
                flags = record.flags & (c.RF_PALETTE_MASK | c.RF_BG_PRIORITY)
                resolved.append(ResolvedRecord(record.x, flags, p0, p1))
            low, high = apply_trigger(low, high, record.table_high, record.trigger)

        # The logical 34 background fetches for rendered scanline y occur after
        # sprite fetches for y and before sprite fetches for y+1.
        low, high = apply_background_line(low, high, background[y])
        lines.append(tuple(resolved))

    stream = encode_line_stream(lines)
    return ResolvedState(
        state_id=state.state_id,
        chr_low_fe=state.chr_low_fe,
        chr_high_fe=state.chr_high_fe,
        lines=lines,
        stream=stream,
        final_low=low,
        final_high=high,
    )


def encode_line_stream(lines: list[tuple[ResolvedRecord, ...]]) -> bytes:
    out = bytearray()
    y = 0
    while y < c.VISIBLE_LINES:
        line = lines[y]
        if not line:
            run = 1
            while y + run < c.VISIBLE_LINES and not lines[y + run] and run < 128:
                run += 1
            out.append(0x80 | (run - 1))
            y += run
            continue
        if len(line) > c.NES_SPRITE_LIMIT:
            raise ValueError("resolved line exceeds NES sprite limit")
        out.append(len(line))
        for record in line:
            out.extend(record.packed())
        y += 1
    return bytes(out)


def visible_signature(state: ResolvedState) -> tuple:
    return tuple(
        tuple((r.x, r.flags, r.p0, r.p1) for r in line)
        for line in state.lines
    )


def resolve_all_initials(
    state: c.CompiledState,
    chr_rom: bytes,
    background: list[tuple[BgFetch, ...]],
) -> dict[tuple[int, int], ResolvedState]:
    result = {}
    for low in (LATCH_FD, LATCH_FE):
        for high in (LATCH_FD, LATCH_FE):
            result[(low, high)] = resolve_state(state, chr_rom, background, low, high)
    return result


def write_binary(states: list[ResolvedState], path: Path) -> None:
    directory_offset = HEADER.size
    streams_offset = directory_offset + DIRECTORY_ENTRY.size * len(states)
    offset = streams_offset
    entries = []
    for state in states:
        entries.append(
            c.BinaryDirectoryEntry(
                state.state_id,
                state.chr_low_fe,
                state.chr_high_fe,
                offset,
                len(state.stream),
                state.record_count,
                state.max_records,
                state.nonblank_lines,
            )
        )
        offset += len(state.stream)

    path.parent.mkdir(parents=True, exist_ok=True)
    flags = FLAG_RESOLVED_PIXELS | FLAG_BACKGROUND_LATCH_SCHEDULE | FLAG_HFLIP_PREAPPLIED
    with path.open("wb") as handle:
        handle.write(
            HEADER.pack(
                MAGIC,
                VERSION,
                RECORD_SIZE,
                c.VISIBLE_LINES,
                c.CROP_LEFT,
                c.CROP_WIDTH,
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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path)
    parser.add_argument("background_fetch_csv", type=Path)
    parser.add_argument(
        "--states-csv",
        type=Path,
        default=Path("docs/live_fight_stream_oam_states.csv"),
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("build/fight_scanlines_resolved.posr"),
    )
    parser.add_argument(
        "--initial-low", choices=("fd", "fe"), default="fe"
    )
    parser.add_argument(
        "--initial-high", choices=("fd", "fe"), default="fd"
    )
    parser.add_argument(
        "--prove-initial-independent",
        action="store_true",
        help="require all four incoming latch pairs to produce identical visible pixels for every state",
    )
    args = parser.parse_args()

    background = load_background_schedule(args.background_fetch_csv)
    chr_rom = pix.read_chr_rom(args.rom)
    states = c.compile_states(args.states_csv)

    if args.prove_initial_independent:
        divergent = []
        chosen: list[ResolvedState] = []
        for state in states:
            variants = resolve_all_initials(state, chr_rom, background)
            signatures = {visible_signature(value) for value in variants.values()}
            if len(signatures) != 1:
                divergent.append(state.state_id)
            chosen.append(variants[(LATCH_FE, LATCH_FD)])
        if divergent:
            preview = ", ".join(str(x) for x in divergent[:20])
            raise SystemExit(
                f"ERROR: {len(divergent)} states depend on incoming latch state; first: {preview}"
            )
        resolved = chosen
        print("all states are visible-pixel independent of incoming latch pair")
    else:
        low = LATCH_FD if args.initial_low == "fd" else LATCH_FE
        high = LATCH_FD if args.initial_high == "fd" else LATCH_FE
        resolved = [resolve_state(state, chr_rom, background, low, high) for state in states]

    write_binary(resolved, args.out)
    print(f"states: {len(resolved)}")
    print(f"records: {sum(x.record_count for x in resolved)}")
    print(f"bytes: {args.out.stat().st_size}")
    print(args.out)


if __name__ == "__main__":
    main()
