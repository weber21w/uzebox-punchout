#!/usr/bin/env python3
"""Compile a conservative literal-span sizing stream for the Punch-Out SPI raster.

v106 changes the intended runtime representation after MMC2/background resolution.
Rather than making the AVR composite up to eight 2-bpp sprite rows, the offline
asset builder can compose the NES result first and emit only horizontal screen
spans whose pixels may differ from the ordinary background renderer.

This ROM-free proof deliberately treats every pixel in every visible selected
8-pixel sprite row as needing replacement, even if the eventual CHR pixel is
transparent. Overlapping/touching rows are merged. Therefore its span widths are
an upper bound for an exact pixel-aware finalizer.

Line encoding (POLS v1 sizing/proof form):
  0x80..0xFF       blank run, 1..128 lines
  0x01..0x7F       number of spans on this line
  per span:
      x             0..239 output X
      length        1..240
      literal[length]

The literal bytes in this proof file are deterministic placeholders. A ROM-
backed finalizer will replace them with already-composited output/color tokens
without changing any offsets or bandwidth measurements.
"""
from __future__ import annotations

import argparse
import csv
import struct
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import compile_spi_fight_latch_candidates as cand

MAGIC = b"POLS"
VERSION = 1
HEADER = struct.Struct("<4sBBBBHHIII")
DIRECTORY_ENTRY = struct.Struct("<HBBIHHBBH")

FLAG_LITERAL_PLACEHOLDERS = 0x00000001
FLAG_FULL_RECT_COVERAGE = 0x00000002
FLAG_OVERLAPS_MERGED = 0x00000004
FLAG_NES_FIRST8_ALREADY_APPLIED = 0x00000008
FLAG_LITERAL_PALETTE_TOKENS = 0x00000010
FLAG_LITERAL_DIRECT_DAC = 0x00000020
FLAG_PIXEL_TRIMMED = 0x00000040


@dataclass(frozen=True)
class Span:
    x: int
    length: int

    @property
    def end(self) -> int:
        return self.x + self.length


@dataclass
class SpanState:
    state_id: int
    chr_low_fe: int
    chr_high_fe: int
    lines: list[tuple[Span, ...]]
    stream: bytes = b""

    @property
    def literal_pixels(self) -> int:
        return sum(span.length for line in self.lines for span in line)

    @property
    def span_count(self) -> int:
        return sum(len(line) for line in self.lines)

    @property
    def nonblank_lines(self) -> int:
        return sum(bool(line) for line in self.lines)

    @property
    def max_spans(self) -> int:
        return max((len(line) for line in self.lines), default=0)

    @property
    def max_literal_pixels(self) -> int:
        return max((sum(s.length for s in line) for line in self.lines), default=0)

    @property
    def max_line_bytes(self) -> int:
        return max((encoded_line_bytes(line) for line in self.lines), default=1)


@dataclass(frozen=True)
class DirectoryEntry:
    state_id: int
    chr_low_fe: int
    chr_high_fe: int
    stream_offset: int
    stream_size: int
    literal_pixels: int
    max_spans: int
    max_line_bytes: int


def visible_interval(record: cand.CandidateRecord) -> tuple[int, int] | None:
    if not record.visible:
        return None
    left = max(record.x, cand.CROP_LEFT)
    right = min(record.x + 8, cand.CROP_RIGHT)
    if left >= right:
        return None
    return left - cand.CROP_LEFT, right - cand.CROP_LEFT


def merge_intervals(intervals: list[tuple[int, int]]) -> tuple[Span, ...]:
    intervals.sort()
    merged: list[list[int]] = []
    for left, right in intervals:
        if not merged or left > merged[-1][1]:
            merged.append([left, right])
        else:
            # Also merges touching intervals (left == previous end), which lets
            # one literal run replace adjacent selected sprite rectangles.
            merged[-1][1] = max(merged[-1][1], right)
    return tuple(Span(left, right - left) for left, right in merged)


def spans_for_line(records: tuple[cand.CandidateRecord, ...]) -> tuple[Span, ...]:
    intervals = []
    for record in records:
        interval = visible_interval(record)
        if interval is not None:
            intervals.append(interval)
    return merge_intervals(intervals)


def encoded_line_bytes(line: tuple[Span, ...]) -> int:
    if not line:
        return 1
    return 1 + sum(2 + span.length for span in line)


def placeholder_byte(state_id: int, scanline: int, x: int) -> int:
    # Non-color deterministic byte used only to make the binary's byte count
    # and parser behavior identical to the future literal-token stream.
    return (state_id * 17 + scanline * 3 + x) & 0xFF


def encode_line_stream(state_id: int, lines: list[tuple[Span, ...]]) -> bytes:
    if len(lines) != cand.VISIBLE_LINES:
        raise ValueError(f"expected {cand.VISIBLE_LINES} lines")
    out = bytearray()
    y = 0
    while y < cand.VISIBLE_LINES:
        line = lines[y]
        if not line:
            run = 1
            while y + run < cand.VISIBLE_LINES and not lines[y + run] and run < 128:
                run += 1
            out.append(0x80 | (run - 1))
            y += run
            continue
        if len(line) >= 0x80:
            raise ValueError("too many literal spans")
        out.append(len(line))
        for span in line:
            if not (0 <= span.x < cand.CROP_WIDTH and 1 <= span.length <= cand.CROP_WIDTH):
                raise ValueError(span)
            if span.end > cand.CROP_WIDTH:
                raise ValueError(span)
            out.extend((span.x, span.length))
            out.extend(
                placeholder_byte(state_id, y, x)
                for x in range(span.x, span.end)
            )
        y += 1
    return bytes(out)


def decode_line_stream(stream: bytes) -> list[tuple[tuple[Span, bytes], ...]]:
    lines: list[tuple[tuple[Span, bytes], ...]] = []
    pos = 0
    while len(lines) < cand.VISIBLE_LINES:
        if pos >= len(stream):
            raise ValueError("truncated POLS stream")
        opcode = stream[pos]
        pos += 1
        if opcode & 0x80:
            run = (opcode & 0x7F) + 1
            if len(lines) + run > cand.VISIBLE_LINES:
                raise ValueError("blank run overruns visible lines")
            lines.extend([tuple()] * run)
            continue
        if opcode == 0:
            raise ValueError("zero span count")
        spans = []
        for _ in range(opcode):
            if pos + 2 > len(stream):
                raise ValueError("truncated span header")
            x, length = stream[pos], stream[pos + 1]
            pos += 2
            if length == 0 or x + length > cand.CROP_WIDTH:
                raise ValueError("invalid span")
            if pos + length > len(stream):
                raise ValueError("truncated literal payload")
            payload = stream[pos:pos + length]
            pos += length
            spans.append((Span(x, length), payload))
        lines.append(tuple(spans))
    if pos != len(stream):
        raise ValueError(f"{len(stream) - pos} trailing POLS bytes")
    return lines


def compile_states(states_csv: Path) -> list[SpanState]:
    source = cand.compile_states(states_csv)
    result = []
    for state in source:
        lines = [spans_for_line(line) for line in state.lines]
        out = SpanState(state.state_id, state.chr_low_fe, state.chr_high_fe, lines)
        out.stream = encode_line_stream(out.state_id, out.lines)
        result.append(out)
    return result


def write_binary(states: list[SpanState], path: Path,
                 flags: int | None = None) -> list[DirectoryEntry]:
    directory_offset = HEADER.size
    streams_offset = directory_offset + len(states) * DIRECTORY_ENTRY.size
    offset = streams_offset
    entries = []
    for state in states:
        if state.literal_pixels > 0xFFFF:
            raise ValueError(f"state {state.state_id} literal-pixel count exceeds directory field")
        entry = DirectoryEntry(
            state.state_id,
            state.chr_low_fe,
            state.chr_high_fe,
            offset,
            len(state.stream),
            state.literal_pixels,
            state.max_spans,
            state.max_line_bytes,
        )
        entries.append(entry)
        offset += len(state.stream)

    if flags is None:
        flags = (
            FLAG_LITERAL_PLACEHOLDERS
            | FLAG_FULL_RECT_COVERAGE
            | FLAG_OVERLAPS_MERGED
            | FLAG_NES_FIRST8_ALREADY_APPLIED
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.write(
            HEADER.pack(
                MAGIC,
                VERSION,
                0,  # variable-length span records
                cand.VISIBLE_LINES,
                cand.CROP_LEFT,
                cand.CROP_WIDTH,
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
                    entry.literal_pixels,
                    entry.max_spans,
                    entry.max_line_bytes,
                    0,
                )
            )
        for state in states:
            handle.write(state.stream)
    return entries


def write_state_csv(states: list[SpanState], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow((
            "oam_state_id", "stream_bytes", "literal_pixels", "span_count",
            "nonblank_lines", "max_spans_per_line", "max_literal_pixels_per_line",
            "max_line_bytes",
        ))
        for state in states:
            writer.writerow((
                state.state_id, len(state.stream), state.literal_pixels,
                state.span_count, state.nonblank_lines, state.max_spans,
                state.max_literal_pixels, state.max_line_bytes,
            ))


def write_profile_csv(states: list[SpanState], sequence_csv: Path, path: Path) -> None:
    by_id = {state.state_id: state for state in states}
    profiles = cand.load_profile_state_sets(sequence_csv)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("opponent", "unique_states_plus_reset", "literal_span_stream_bytes"))
        for opponent, ids in profiles.items():
            writer.writerow((opponent, len(ids), sum(len(by_id[i].stream) for i in ids)))


def write_summary(states: list[SpanState], binary_path: Path, sequence_csv: Path, path: Path) -> None:
    total_stream = sum(len(s.stream) for s in states)
    total_pixels = sum(s.literal_pixels for s in states)
    total_spans = sum(s.span_count for s in states)
    max_pixels = max(s.max_literal_pixels for s in states)
    max_spans = max(s.max_spans for s in states)
    max_line = max(s.max_line_bytes for s in states)
    visible_clocks = cand.CROP_WIDTH * 6
    line_clocks = 1820
    spi_clocks = max_line * 20
    occupancy = Counter()
    width_hist = Counter()
    worst = []
    for state in states:
        for y, line in enumerate(state.lines):
            occupancy[len(line)] += 1
            width = sum(s.length for s in line)
            width_hist[width] += 1
            if encoded_line_bytes(line) == max_line:
                worst.append((state.state_id, y, line))

    by_id = {s.state_id: s for s in states}
    profiles = cand.load_profile_state_sets(sequence_csv)
    profile_rows = [
        (name, len(ids), sum(len(by_id[i].stream) for i in ids))
        for name, ids in profiles.items()
    ]
    profile_rows.sort(key=lambda x: x[2], reverse=True)

    text = [
        "Punch-Out conservative literal-span SPI proof (v106)",
        "===================================================",
        "",
        f"OAM states: {len(states)}",
        f"State/scanline combinations: {len(states) * cand.VISIBLE_LINES}",
        f"Compressed stream bytes: {total_stream}",
        f"POLS bytes including directory: {binary_path.stat().st_size}",
        f"Literal placeholder pixels: {total_pixels}",
        f"Merged spans: {total_spans}",
        "",
        "Conservative rule:",
        "  every pixel covered by a visible first-eight 8px sprite row is literal",
        "  even if its eventual CHR pixel is transparent; overlaps/touching rows merge",
        "  so a real ROM-backed pixel compositor can only keep or reduce this payload",
        "",
        f"Maximum covered pixels on one line: {max_pixels}",
        f"Maximum separate spans on one line: {max_spans}",
        f"Worst line bytes: {max_line}",
        f"  encoding = 1 span-count byte + span x/length headers + literal pixels",
        f"At 20 clocks/SPI byte: {spi_clocks} clocks",
        f"Visible interval: {visible_clocks} clocks ({spi_clocks / visible_clocks * 100:.1f}% serial utilization)",
        f"Whole Uzebox line: {line_clocks} clocks ({spi_clocks / line_clocks * 100:.1f}% serial utilization)",
        f"Two worst-case line buffers: {2 * max_line} SRAM bytes",
        "",
        "The key runtime consequence is that MMC2, transparency, sprite/sprite priority,",
        "behind-background priority, clipping and H/V flipping can all be settled offline.",
        "The raster only needs to replace already-known horizontal background intervals.",
        "",
        "Span-count occupancy:",
    ]
    for count in sorted(occupancy):
        text.append(f"  {count}: {occupancy[count]}")
    text += ["", "Worst-line locations:"]
    for state_id, y, line in worst[:20]:
        desc = ", ".join(f"x={s.x} len={s.length}" for s in line)
        text.append(f"  state {state_id} line {y}: {desc}")
    text += ["", "Per-bout conservative literal-span working sets:"]
    for name, count, size in profile_rows:
        text.append(f"  {name}: {count} states, {size} stream bytes")
    text += [
        "",
        "Optional packed fallback:",
        "  if the final raster uses 4-bit color tokens, two literal pixels can share a byte;",
        "  the 64-pixel worst line would fall from 67 to 35 bytes, but unpacking costs raster cycles.",
        "  v106 keeps the 8-bit literal-token path because it makes each replacement pixel simple.",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(text) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--states-csv", type=Path, default=Path("docs/live_fight_stream_oam_states.csv"))
    parser.add_argument("--sequence-csv", type=Path, default=Path("docs/live_fight_stream_oam_sequences.csv"))
    parser.add_argument("--out", type=Path, default=Path("data/spi/fight_scanlines_literal_spans.pols"))
    parser.add_argument("--state-csv", type=Path, default=Path("docs/spi_fight_literal_span_states.csv"))
    parser.add_argument("--profile-csv", type=Path, default=Path("docs/spi_fight_literal_span_profiles.csv"))
    parser.add_argument("--summary", type=Path, default=Path("docs/spi_fight_literal_spans_summary.txt"))
    args = parser.parse_args()

    states = compile_states(args.states_csv)
    write_binary(states, args.out)
    write_state_csv(states, args.state_csv)
    write_profile_csv(states, args.sequence_csv, args.profile_csv)
    write_summary(states, args.out, args.sequence_csv, args.summary)
    print(f"states: {len(states)}")
    print(f"stream bytes: {sum(len(s.stream) for s in states)}")
    print(f"binary bytes: {args.out.stat().st_size}")
    print(f"max literal pixels/line: {max(s.max_literal_pixels for s in states)}")
    print(f"max spans/line: {max(s.max_spans for s in states)}")
    print(f"max line bytes: {max(s.max_line_bytes for s in states)}")
    print(args.out)


if __name__ == "__main__":
    main()
