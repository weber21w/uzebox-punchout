#!/usr/bin/env python3
"""Exhaustive ROM-free tests for the structural SPI scanline compiler."""
from __future__ import annotations

import csv
import tempfile
from pathlib import Path

from compile_spi_fight_scanlines import (
    CROP_LEFT,
    CROP_WIDTH,
    FLAG_ALL64_OAM_EVALUATION,
    FLAG_STRUCTURAL_RECORDS,
    VISIBLE_LINES,
    audit_displacement,
    compile_states,
    decode_line_stream,
    evaluate_first_eight,
    parse_oam,
    read_binary,
    stream_for_entry,
    structural_line,
    write_binary,
)

ROOT = Path(__file__).resolve().parents[1]
STATES_CSV = ROOT / "docs/live_fight_stream_oam_states.csv"


def plain(line):
    return tuple((r.x, r.attr, r.tile, r.row) for r in line)


def main() -> None:
    states = compile_states(STATES_CSV)
    assert len(states) == 489, len(states)
    assert max(state.max_records for state in states) == 8
    assert sum(state.emitted_records for state in states) == 195226

    # Regression for the subtle v103 bug: OAM 0 is in-range on state 1 line 94
    # and consumes one of the NES's eight slots, even though it is outside the
    # cropped viewport and is not emitted as a visual record.
    with STATES_CSV.open(newline="", encoding="utf-8") as handle:
        rows = {int(row["oam_state_id"]): row for row in csv.DictReader(handle)}
    oam = parse_oam(rows[1]["oam_hex"])
    assert evaluate_first_eight(oam, 94) == (0, 3, 4, 5, 6, 7, 8, 9)
    selected, visible = structural_line(oam, 94)
    assert selected == (0, 3, 4, 5, 6, 7, 8, 9)
    assert tuple(r.oam_index for r in visible) == (3, 4, 5, 6, 7, 8, 9)

    changed, total = audit_displacement(STATES_CSV)
    assert changed == 2183, changed
    assert total == 489 * VISIBLE_LINES

    # Every compressed stream must round-trip exactly.
    for state in states:
        decoded = decode_line_stream(state.stream)
        assert len(decoded) == VISIBLE_LINES
        assert [plain(x) for x in decoded] == [plain(x) for x in state.lines]

    # Whole binary directory and stream offsets must round-trip too.
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "fight.posl"
        original_entries = write_binary(states, path)
        header, entries, data = read_binary(path)
        assert header["crop_left"] == CROP_LEFT
        assert header["crop_width"] == CROP_WIDTH
        assert header["state_count"] == 489
        assert header["flags"] & FLAG_STRUCTURAL_RECORDS
        assert header["flags"] & FLAG_ALL64_OAM_EVALUATION
        assert entries == original_entries
        by_id = {state.state_id: state for state in states}
        for entry in entries:
            decoded = decode_line_stream(stream_for_entry(data, entry))
            state = by_id[entry.state_id]
            assert [plain(x) for x in decoded] == [plain(x) for x in state.lines]
            assert entry.emitted_records == state.emitted_records
            assert entry.max_records == state.max_records
            assert entry.nonblank_lines == state.nonblank_lines

    print("PASS: 489 states / 109536 scanlines")
    print("PASS: all-64 OAM first-eight evaluation")
    print("PASS: 2183 v103 latch-slot displacement cases covered")
    print("PASS: 195226 structural records round-trip")
    print("PASS: POSL directory/stream binary round-trip")


if __name__ == "__main__":
    main()
