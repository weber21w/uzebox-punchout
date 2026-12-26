#!/usr/bin/env python3
"""ROM-free tests for v105 MMC2 latch-aware scanline candidates."""
from __future__ import annotations

import csv
import tempfile
from pathlib import Path

import compile_spi_fight_latch_candidates as c
import finalize_spi_fight_pixels as f

ROOT = Path(__file__).resolve().parents[1]
STATES = ROOT / "docs/live_fight_stream_oam_states.csv"
SEQUENCES = ROOT / "docs/live_fight_stream_oam_sequences.csv"


def plain(line):
    return tuple((r.x, r.flags, r.fd_bank, r.fe_bank, r.tile, r.row) for r in line)


def make_synthetic_chr() -> bytes:
    # 32 banks.  Give every tile row deterministic plane bytes that expose the
    # selected bank, tile, row, and bit reversal without requiring a real ROM.
    data = bytearray(32 * 4096)
    for bank in range(32):
        for tile in range(256):
            base = bank * 4096 + tile * 16
            for row in range(8):
                data[base + row] = (bank * 13 + tile * 3 + row * 17) & 0xFF
                data[base + 8 + row] = (bank * 29 + tile * 5 + row * 7 + 0x55) & 0xFF
    return bytes(data)


def main() -> None:
    states = c.compile_states(STATES)
    assert len(states) == 489
    assert sum(s.visible_records for s in states) == 195226
    assert sum(s.control_records for s in states) == 4401
    assert sum(s.encoded_records for s in states) == 199627, sum(s.encoded_records for s in states)
    assert sum(len(s.stream) for s in states) == 1237596, sum(len(s.stream) for s in states)
    assert max(s.max_records for s in states) == 8

    # Precise MMC2 trigger behavior.  Low table is exact-row-only; high table
    # uses all 8 rows of the trigger tile.
    assert c.mmc2_trigger_for_address(0x0FD8) == c.RF_TRIGGER_FD
    assert c.mmc2_trigger_for_address(0x0FD9) == c.RF_TRIGGER_NONE
    assert c.mmc2_trigger_for_address(0x0FE8) == c.RF_TRIGGER_FE
    assert c.mmc2_trigger_for_address(0x0FEF) == c.RF_TRIGGER_NONE
    for address in range(0x1FD8, 0x1FE0):
        assert c.mmc2_trigger_for_address(address) == c.RF_TRIGGER_FD
    for address in range(0x1FE8, 0x1FF0):
        assert c.mmc2_trigger_for_address(address) == c.RF_TRIGGER_FE

    # 8x16 pattern addressing regressions.
    assert c.sprite_plane1_address(0xFE, 0) == 0x0FE8
    assert c.sprite_plane1_address(0xFC, 8) == 0x0FD8
    assert c.sprite_plane1_address(0xFD, 8) == 0x1FD8
    assert c.sprite_plane1_address(0xFF, 0) == 0x1FE8

    # State 0 contains the fixed control sprites.  The low FE trigger appears
    # at scanline 1; the high FD trigger appears when tile $FD reaches its
    # lower 8x8 half.  These records are invisible but must survive compilation.
    s0 = states[0]
    line1 = s0.lines[1]
    assert any((not r.visible) and (not r.table_high) and r.trigger == c.RF_TRIGGER_FE for r in line1)
    line9 = s0.lines[9]
    assert any((not r.visible) and r.table_high and r.trigger == c.RF_TRIGGER_FD for r in line9)

    # Every compressed stream round-trips exactly.
    for state in states:
        decoded = c.decode_line_stream(state.stream)
        assert [plain(line) for line in decoded] == [plain(line) for line in state.lines]

    # Binary directory/offset round trip.
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "fight.posc"
        entries0 = c.write_binary(states, path)
        header, entries1, data = c.read_binary(path)
        assert entries0 == entries1
        assert header["record_size"] == 6
        assert header["flags"] & c.FLAG_MMC2_READ_THEN_FLIP
        assert header["flags"] & c.FLAG_CONTROL_FETCHES_RETAINED
        for state, entry in zip(states, entries1):
            decoded = c.decode_line_stream(c.stream_for_entry(data, entry))
            assert [plain(line) for line in decoded] == [plain(line) for line in state.lines]

    # Pixel finalizer unit tests on synthetic CHR.  Verify candidate banks,
    # 8x16 lower-half addressing, and pre-applied horizontal flip.
    chr_rom = make_synthetic_chr()
    tile = 0x24
    row = 11
    fd_bank = 5
    fe_bank = 17
    fd = f.row_bytes(chr_rom, fd_bank, tile, row, False)
    fe = f.row_bytes(chr_rom, fe_bank, tile, row, False)
    assert fd != fe
    assert f.row_bytes(chr_rom, fd_bank, tile, row, True) == tuple(f.reverse_bits(x) for x in fd)

    # Profile working sets are smaller than the all-opponent corpus and reset 0
    # is included in each one.
    profiles = c.load_profile_state_sets(SEQUENCES)
    assert len(profiles) == 15
    assert all(0 in ids for ids in profiles.values())
    assert "Mike Tyson" in profiles

    print("PASS: 489 latch-aware states / all scanlines")
    print("PASS: exact MMC2 low/high trigger ranges")
    print("PASS: invisible latch-control fetches retained")
    print("PASS: candidate stream binary round-trip")
    print("PASS: synthetic dual-bank pixel finalizer")
    print("PASS: per-bout working-set extraction")


if __name__ == "__main__":
    main()
