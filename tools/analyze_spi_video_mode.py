#!/usr/bin/env python3
"""Punch-Out Uzebox SPI video-mode feasibility audit.

The important correctness detail is that NES sprite evaluation scans OAM 0..63
and stops after eight in-range entries.  Punch-Out reserves OAM 0..2 for MMC2
latch control; those entries are hardware-only, but they still consume sprite
evaluation slots.  Visible records are filtered only *after* first-eight
selection.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path

from compile_spi_fight_scanlines import (
    CROP_LEFT,
    CROP_RIGHT,
    NES_SPRITE_LIMIT,
    VISIBLE_LINES,
    audit_displacement,
    evaluate_first_eight,
    parse_oam,
    structural_line,
)

CPU_HZ = 28_636_360
LINE_CYCLES = 1820
VISIBLE_PIXELS = 240
CLOCKS_PER_PIXEL = 6
SPI_LAUNCH_TO_READ_CYCLES = 20


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--states-csv",
        type=Path,
        default=Path("docs/live_fight_stream_oam_states.csv"),
    )
    ap.add_argument(
        "--summary",
        type=Path,
        default=Path("docs/spi_video_mode_feasibility_summary.txt"),
    )
    args = ap.parse_args()

    state_selected_max_hist = Counter()
    state_emitted_max_hist = Counter()
    selected_line_hist = Counter()
    emitted_line_hist = Counter()
    state_count = 0
    global_selected_max = 0
    global_emitted_max = 0

    with args.states_csv.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            oam = parse_oam(row["oam_hex"])
            selected_max = 0
            emitted_max = 0
            for scanline in range(VISIBLE_LINES):
                selected = evaluate_first_eight(oam, scanline)
                _, emitted = structural_line(oam, scanline)
                selected_line_hist[len(selected)] += 1
                emitted_line_hist[len(emitted)] += 1
                selected_max = max(selected_max, len(selected))
                emitted_max = max(emitted_max, len(emitted))
            state_selected_max_hist[selected_max] += 1
            state_emitted_max_hist[emitted_max] += 1
            global_selected_max = max(global_selected_max, selected_max)
            global_emitted_max = max(global_emitted_max, emitted_max)
            state_count += 1

    displacement, total_lines = audit_displacement(args.states_csv)
    visible_cycles = VISIBLE_PIXELS * CLOCKS_PER_PIXEL
    nonvisible_cycles = LINE_CYCLES - visible_cycles
    line_us = LINE_CYCLES / CPU_HZ * 1_000_000.0

    lines = [
        "Punch-Out SPI video-mode feasibility audit",
        "===========================================",
        "",
        f"Extracted persistent OAM states audited: {state_count}",
        f"Visible scanlines audited per state: {VISIBLE_LINES}",
        f"NES source crop: x={CROP_LEFT}..{CROP_RIGHT - 1} -> {VISIBLE_PIXELS} output pixels",
        f"Maximum NES hardware-selected sprites on any scanline: {global_selected_max}",
        f"Maximum emitted visible records after latch/crop filtering: {global_emitted_max}",
        "",
        "Correct NES first-eight rule:",
        "  Evaluate OAM 0..63 first; only then remove OAM 0..2 latch-control sprites",
        "  and horizontally cropped sprites from the custom renderer's record list.",
        f"  The older index-3-first approximation changes the visible first-eight result on {displacement}",
        f"  of {total_lines} recovered state/scanline combinations.",
        "",
        "State maximum hardware-selected occupancy histogram:",
    ]
    for n in sorted(state_selected_max_hist):
        lines.append(f"  {n} sprites: {state_selected_max_hist[n]} states")
    lines += ["", "State maximum emitted-record occupancy histogram:"]
    for n in sorted(state_emitted_max_hist):
        lines.append(f"  {n} records: {state_emitted_max_hist[n]} states")

    lines += [
        "",
        "Proposed raster budget:",
        f"  CPU: {CPU_HZ} Hz",
        f"  Full line: {LINE_CYCLES} clocks ({line_us:.3f} us)",
        f"  Visible: {VISIBLE_PIXELS} pixels * {CLOCKS_PER_PIXEL} clocks = {visible_cycles} clocks",
        f"  Sync/porch/non-visible remainder: {nonvisible_cycles} clocks",
        f"  Conservative SPI launch-to-read spacing: {SPI_LAUNCH_TO_READ_CYCLES} clocks/byte",
        "",
        "Sequential one-line-lookahead SPI budget:",
        f"  Max final line bytes: 1 control + {NES_SPRITE_LIMIT} * 4-byte records = {1 + NES_SPRITE_LIMIT * 4}",
        f"  Serial transfer time at conservative cadence: {(1 + NES_SPRITE_LIMIT * 4) * SPI_LAUNCH_TO_READ_CYCLES} clocks",
        f"  Serial capacity inside one visible interval: {visible_cycles // SPI_LAUNCH_TO_READ_CYCLES} bytes",
        f"  Worst-case serial utilization: {(1 + NES_SPRITE_LIMIT * 4) * SPI_LAUNCH_TO_READ_CYCLES / visible_cycles * 100.0:.1f}%",
        f"  Double-buffer storage: 2 * {1 + NES_SPRITE_LIMIT * 4} = {2 * (1 + NES_SPRITE_LIMIT * 4)} SRAM bytes",
        "",
        "Interpretation:",
        "  Correct inclusion of the MMC2 latch sprites does not break the bandwidth bound;",
        "  it can only displace later visible sprites from the NES first-eight set.  The custom",
        "  mode should reproduce that selection exactly, then emit at most eight four-byte rows.",
        "",
        "  Keep ring/HUD rendering local and sequentially stream dynamic sprite rows from SPI.",
        "  The companion structural compiler measures the complete 489-state stream footprint",
        "  without embedding CHR graphics: tools/compile_spi_fight_scanlines.py.",
    ]

    args.summary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(args.summary)


if __name__ == "__main__":
    main()
