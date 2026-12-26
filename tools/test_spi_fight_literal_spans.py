#!/usr/bin/env python3
"""Exhaustive ROM-free tests for v106 conservative literal spans."""
from __future__ import annotations

from pathlib import Path

import compile_spi_fight_latch_candidates as cand
import compile_spi_fight_literal_spans as spans

ROOT = Path(__file__).resolve().parents[1]
STATES = ROOT / "docs/live_fight_stream_oam_states.csv"
SEQUENCES = ROOT / "docs/live_fight_stream_oam_sequences.csv"


def points_for_records(line: tuple[cand.CandidateRecord, ...]) -> set[int]:
    out = set()
    for record in line:
        interval = spans.visible_interval(record)
        if interval is not None:
            out.update(range(*interval))
    return out


def points_for_spans(line: tuple[spans.Span, ...]) -> set[int]:
    out = set()
    for span in line:
        out.update(range(span.x, span.end))
    return out


def main() -> None:
    source = cand.compile_states(STATES)
    compiled = spans.compile_states(STATES)
    assert len(source) == len(compiled) == 489

    max_pixels = 0
    max_spans = 0
    max_line_bytes = 0
    worst = None
    for src_state, span_state in zip(source, compiled):
        assert src_state.state_id == span_state.state_id
        decoded = spans.decode_line_stream(span_state.stream)
        assert len(decoded) == cand.VISIBLE_LINES
        for y, (src_line, span_line, decoded_line) in enumerate(zip(src_state.lines, span_state.lines, decoded)):
            # The merged span union must exactly equal the union of every visible
            # selected sprite's clipped 8px rectangle -- no lost or extra pixels.
            assert points_for_records(src_line) == points_for_spans(span_line)

            # Spans are sorted, disjoint and non-touching because touching input
            # intervals are deliberately merged.
            last_end = -1
            for span in span_line:
                assert 0 <= span.x < cand.CROP_WIDTH
                assert 1 <= span.length <= cand.CROP_WIDTH
                assert span.end <= cand.CROP_WIDTH
                assert span.x > last_end
                last_end = span.end

            # Binary round trip preserves headers, widths and exact placeholder payload.
            assert len(decoded_line) == len(span_line)
            for (decoded_span, payload), expected_span in zip(decoded_line, span_line):
                assert decoded_span == expected_span
                assert len(payload) == expected_span.length
                expected = bytes(
                    spans.placeholder_byte(span_state.state_id, y, x)
                    for x in range(expected_span.x, expected_span.end)
                )
                assert payload == expected

            pixels = sum(s.length for s in span_line)
            line_bytes = spans.encoded_line_bytes(span_line)
            if line_bytes > max_line_bytes:
                worst = (span_state.state_id, y, span_line)
            max_pixels = max(max_pixels, pixels)
            max_spans = max(max_spans, len(span_line))
            max_line_bytes = max(max_line_bytes, line_bytes)

    assert max_pixels == 64, max_pixels
    assert max_spans == 3, max_spans
    assert max_line_bytes == 67, max_line_bytes
    assert worst is not None

    profiles = cand.load_profile_state_sets(SEQUENCES)
    known = {s.state_id for s in compiled}
    assert profiles
    for ids in profiles.values():
        assert 0 in ids
        assert ids <= known

    # The 8-bit literal representation fits inside one 1820-clock Uzebox line
    # even using the conservative 20-clock launch-to-read SPI cadence.
    assert max_line_bytes * 20 < 1820
    # It is intentionally close to the 1440-clock visible interval, documenting
    # why prefetch scheduling must use porch/sync slack as well as visible pixels.
    assert max_line_bytes * 20 < cand.CROP_WIDTH * 6
    assert (cand.CROP_WIDTH * 6) - max_line_bytes * 20 == 100

    # Two complete worst-case line buffers are still small compared with a
    # framebuffer and are the only mandatory sprite-raster SRAM payload here.
    assert max_line_bytes * 2 == 134

    print(f"PASS: {len(compiled)} states / {len(compiled) * cand.VISIBLE_LINES} scanlines")
    print(f"PASS: max literal coverage {max_pixels} pixels, max spans {max_spans}")
    print(f"PASS: worst line {max_line_bytes} bytes = {max_line_bytes * 20} SPI clocks")
    print("PASS: conservative coverage union and POLS round trip")


if __name__ == "__main__":
    main()
