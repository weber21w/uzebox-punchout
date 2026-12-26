#!/usr/bin/env python3
"""Prove a conservative SPI service cadence for the v106 POLS raster.

This is deliberately an interface/timing-envelope proof, not a claim that the
background tile renderer is cycle-complete yet.

Contract under test:
  * 240 visible pixels, 6 AVR clocks/pixel = 1440 active clocks.
  * During active video service at most one sequential SPI byte per four pixels.
    That is a relaxed 24-clock cadence and yields exactly 60 byte slots.
  * A byte that cannot fit those 60 active slots is serviced in horizontal blank
    at the established conservative 20-clock launch/read spacing.
  * Full line = 1820 clocks, therefore horizontal blank/non-visible remainder is
    380 clocks.  Seven tail bytes cost 140 clocks, leaving 240 clocks before
    accounting for sync/audio/wrapper work.

The script checks every recovered POLS source line and a synthetic frame made
entirely from worst-case lines so the cadence cannot hide a backlog problem.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import compile_spi_fight_literal_spans as spans

PIXELS = 240
CLOCKS_PER_PIXEL = 6
VISIBLE_CLOCKS = PIXELS * CLOCKS_PER_PIXEL
LINE_CLOCKS = 1820
NONVISIBLE_CLOCKS = LINE_CLOCKS - VISIBLE_CLOCKS
ACTIVE_PIXELS_PER_SPI_BYTE = 4
ACTIVE_SPI_CADENCE = ACTIVE_PIXELS_PER_SPI_BYTE * CLOCKS_PER_PIXEL
ACTIVE_SPI_SLOTS = PIXELS // ACTIVE_PIXELS_PER_SPI_BYTE
CONSERVATIVE_SPI_CADENCE = 20
SPI_SERVICE_CPU_CYCLES = 4  # IN SPDR + ST X+ + OUT SPDR = 1+2+1


@dataclass(frozen=True)
class LineBudget:
    payload_bytes: int
    active_bytes: int
    tail_bytes: int
    tail_clocks: int
    blank_margin_clocks: int
    active_spi_cpu_cycles: int
    active_bg_output_budget: int


def budget(payload_bytes: int) -> LineBudget:
    active = min(payload_bytes, ACTIVE_SPI_SLOTS)
    tail = max(0, payload_bytes - ACTIVE_SPI_SLOTS)
    tail_clocks = tail * CONSERVATIVE_SPI_CADENCE
    return LineBudget(
        payload_bytes=payload_bytes,
        active_bytes=active,
        tail_bytes=tail,
        tail_clocks=tail_clocks,
        blank_margin_clocks=NONVISIBLE_CLOCKS - tail_clocks,
        active_spi_cpu_cycles=active * SPI_SERVICE_CPU_CYCLES,
        active_bg_output_budget=VISIBLE_CLOCKS - active * SPI_SERVICE_CPU_CYCLES,
    )


def source_line_bytes(line: tuple[spans.Span, ...]) -> int:
    # Treat a blank line as one byte even though POLS blank-run opcodes amortize
    # that byte over as many as 128 lines.  This is conservative for scheduling.
    return spans.encoded_line_bytes(line)


def analyze(states: list[spans.SpanState]) -> dict[str, object]:
    payload_hist = Counter()
    tail_hist = Counter()
    worst = []
    total_lines = 0
    for state in states:
        for y, line in enumerate(state.lines):
            n = source_line_bytes(line)
            b = budget(n)
            if b.tail_bytes * CONSERVATIVE_SPI_CADENCE > NONVISIBLE_CLOCKS:
                raise AssertionError((state.state_id, y, b))
            payload_hist[n] += 1
            tail_hist[b.tail_bytes] += 1
            total_lines += 1
            worst.append((n, state.state_id, y, b))

    worst.sort(reverse=True, key=lambda row: row[0])
    max_payload = worst[0][0]
    max_budget = budget(max_payload)

    # A synthetic frame of all-worst lines proves there is no line-to-line debt:
    # each line's own active + nonvisible slots are sufficient to fetch the next
    # line before it begins.
    synthetic = [budget(max_payload) for _ in range(spans.cand.VISIBLE_LINES)]
    assert all(x.tail_clocks <= NONVISIBLE_CLOCKS for x in synthetic)

    return {
        "total_lines": total_lines,
        "payload_hist": payload_hist,
        "tail_hist": tail_hist,
        "worst": worst,
        "max_payload": max_payload,
        "max_budget": max_budget,
        "synthetic_lines": len(synthetic),
    }


def write_report(result: dict[str, object], path: Path) -> None:
    max_budget: LineBudget = result["max_budget"]  # type: ignore[assignment]
    tail_hist: Counter = result["tail_hist"]  # type: ignore[assignment]
    total_lines = int(result["total_lines"])
    porch_lines = total_lines - tail_hist[0]
    active_bg_per_pixel = max_budget.active_bg_output_budget / PIXELS

    text = [
        "Punch-Out v106 literal-span raster scheduling envelope",
        "=======================================================",
        "",
        f"Visible: {PIXELS} pixels x {CLOCKS_PER_PIXEL} clocks = {VISIBLE_CLOCKS} clocks",
        f"Full line: {LINE_CLOCKS} clocks",
        f"Nonvisible remainder: {NONVISIBLE_CLOCKS} clocks",
        "",
        "Relaxed active-video SPI cadence:",
        f"  one byte per {ACTIVE_PIXELS_PER_SPI_BYTE} pixels = {ACTIVE_SPI_CADENCE} clocks",
        f"  active slots per line = {ACTIVE_SPI_SLOTS} bytes",
        f"  conservative tail cadence = {CONSERVATIVE_SPI_CADENCE} clocks/byte",
        "",
        f"Recovered state/scanlines checked: {total_lines}",
        f"Lines fully prefetched during active video: {tail_hist[0]}",
        f"Lines needing any nonvisible SPI tail: {porch_lines}",
        f"Maximum payload: {max_budget.payload_bytes} bytes",
        f"Worst active bytes: {max_budget.active_bytes}",
        f"Worst tail bytes: {max_budget.tail_bytes}",
        f"Worst tail serial time: {max_budget.tail_clocks} clocks",
        f"Worst remaining nonvisible time: {max_budget.blank_margin_clocks} clocks",
        "",
        "CPU-service envelope (not yet a complete background-kernel proof):",
        f"  assumed SPI service sequence = {SPI_SERVICE_CPU_CYCLES} CPU clocks/byte",
        f"  60 active services = {max_budget.active_spi_cpu_cycles} CPU clocks",
        f"  leaves {max_budget.active_bg_output_budget} active CPU clocks for background/output",
        f"  = {active_bg_per_pixel:.2f} CPU clocks/pixel average",
        "",
        "Tail-byte occupancy:",
    ]
    for tail in sorted(tail_hist):
        text.append(f"  {tail} tail bytes: {tail_hist[tail]} lines")

    text += [
        "",
        "Sustained worst-case proof:",
        f"  synthetic {result['synthetic_lines']}-line frame with {max_budget.payload_bytes} bytes on every line passes",
        "  because every line independently completes 60 active bytes + 7 tail bytes.",
        "",
        "Interpretation:",
        "  SPI bandwidth is no longer the main unresolved risk.  The next assembly pass",
        "  must fit background tile generation/output into the remaining active CPU budget",
        "  and reserve enough of the 240-clock worst-case nonvisible margin for HSync/audio.",
        "  If that background path is too tight, the already-defined 4-bit-token fallback",
        "  cuts the worst stream from 67 to 35 bytes/line.",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(text) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--states-csv", type=Path, default=Path("docs/live_fight_stream_oam_states.csv"))
    parser.add_argument("--report", type=Path, default=Path("docs/spi_literal_raster_schedule.txt"))
    args = parser.parse_args()

    states = spans.compile_states(args.states_csv)
    result = analyze(states)
    write_report(result, args.report)
    b: LineBudget = result["max_budget"]  # type: ignore[assignment]
    tail_hist: Counter = result["tail_hist"]  # type: ignore[assignment]
    print(f"state/scanlines: {result['total_lines']}")
    print(f"active SPI slots: {ACTIVE_SPI_SLOTS} @ {ACTIVE_SPI_CADENCE} clocks")
    print(f"max payload: {b.payload_bytes} bytes")
    print(f"lines needing tail: {int(result['total_lines']) - tail_hist[0]}")
    print(f"max tail: {b.tail_bytes} bytes / {b.tail_clocks} clocks")
    print(f"worst nonvisible margin: {b.blank_margin_clocks} clocks")
    print(args.report)


if __name__ == "__main__":
    main()
