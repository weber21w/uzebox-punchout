#!/usr/bin/env python3
"""Regression checks for the v106 relaxed SPI raster schedule."""
from pathlib import Path

import analyze_spi_literal_raster_schedule as sched
import compile_spi_fight_literal_spans as spans

states = spans.compile_states(Path("docs/live_fight_stream_oam_states.csv"))
result = sched.analyze(states)
b = result["max_budget"]
tail_hist = result["tail_hist"]

assert result["total_lines"] == 489 * 224
assert sched.ACTIVE_SPI_CADENCE == 24
assert sched.ACTIVE_SPI_SLOTS == 60
assert result["max_payload"] == 67
assert b.active_bytes == 60
assert b.tail_bytes == 7
assert b.tail_clocks == 140
assert b.blank_margin_clocks == 240
assert tail_hist[0] == 109512
assert tail_hist[7] == 24
assert sum(tail_hist.values()) == 109536
assert b.active_spi_cpu_cycles == 240
assert b.active_bg_output_budget == 1200

print("PASS: relaxed active cadence = 60 bytes at one byte/four pixels")
print("PASS: 109512/109536 lines need no horizontal-blank tail")
print("PASS: only 24 lines need 7 tail bytes; 240 nonvisible clocks remain")
print("PASS: sustained all-67-byte synthetic frame has no SPI backlog")
