#!/usr/bin/env python3
"""Synthetic tests for the v105 MMC2 background/sprite latch scheduler."""
from __future__ import annotations

from pathlib import Path
import sys

import compile_spi_fight_latch_candidates as c
import finalize_spi_fight_pixels as pix
import resolve_spi_fight_with_bg_latches as r


def synthetic_fetches(y: int, table_high: bool, fine_y: int, trigger_tile: int | None = None):
    out = []
    for i in range(34):
        tile = 0x10
        if trigger_tile is not None and i == 33:
            tile = trigger_tile
        out.append(r.BgFetch(y, i, tile, fine_y, table_high))
    return tuple(out)


def main() -> None:
    # Low MMC2 latch reacts only to the exact second-plane row-0 address.
    low_fd = synthetic_fetches(0, False, 0, 0xFD)
    assert r.apply_background_line(r.LATCH_FE, r.LATCH_FE, low_fd)[0] == r.LATCH_FD
    low_fd_row1 = synthetic_fetches(0, False, 1, 0xFD)
    assert r.apply_background_line(r.LATCH_FE, r.LATCH_FE, low_fd_row1)[0] == r.LATCH_FE

    # High latch reacts on all 8 rows.
    for fine_y in range(8):
        high_fe = synthetic_fetches(0, True, fine_y, 0xFE)
        assert r.apply_background_line(r.LATCH_FD, r.LATCH_FD, high_fe)[1] == r.LATCH_FE

    # Offscreen fetch #33 still changes the latch.  This is precisely why the
    # resolver consumes all 34 logical background fetches rather than only the
    # 32 normally visible tile columns.
    line = list(synthetic_fetches(0, True, 4, None))
    line[33] = r.BgFetch(0, 33, 0xFD, 4, True)
    assert r.apply_background_line(r.LATCH_FE, r.LATCH_FE, tuple(line))[1] == r.LATCH_FD

    # Read-then-flip sprite semantics: a triggering record is decoded from the
    # incoming candidate, then changes the latch for the following record.
    flags_trigger = c.RF_TABLE_HIGH | (c.RF_TRIGGER_FD << c.RF_TRIGGER_SHIFT) | c.RF_VISIBLE
    first = c.CandidateRecord(20, flags_trigger, 1, 2, 0xFD, 8)
    second = c.CandidateRecord(28, c.RF_TABLE_HIGH | c.RF_VISIBLE, 1, 2, 0x20, 0)
    chr_rom = bytearray(32 * 4096)
    # Distinct bank signatures for a convenient row.
    for bank, value in ((1, 0x12), (2, 0xE1)):
        for tile in range(256):
            off = bank * 4096 + tile * 16
            for row in range(8):
                chr_rom[off + row] = value
                chr_rom[off + 8 + row] = value ^ 0xFF
    p_first = r.choose_pixels(first, bytes(chr_rom), r.LATCH_FD, r.LATCH_FE)
    assert p_first[0] == 0xE1  # trigger tile itself still reads old FE bank
    low, high = r.apply_trigger(r.LATCH_FD, r.LATCH_FE, True, first.trigger)
    assert high == r.LATCH_FD
    p_second = r.choose_pixels(second, bytes(chr_rom), low, high)
    assert p_second[0] == 0x12

    print("PASS: low-table exact-row MMC2 triggers")
    print("PASS: high-table 8-row MMC2 triggers")
    print("PASS: all 34 background fetches affect latch schedule")
    print("PASS: sprite trigger read-then-flip ordering")


if __name__ == "__main__":
    main()
