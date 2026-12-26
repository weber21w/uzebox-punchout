#!/usr/bin/env python3
"""Trace v90 exact $B4FB-$B524 staged contact-FX side path."""

import csv
import sys

RESULT_WAIT = 0x01
RESULT_SOUND_ONLY = 0x03
RESULT_DEFER_WAIT = 0x1C
RESULT_DEFER_EMIT = 0x1D
FX_NONE = 0
FX_OPPONENT = 2
FX_OTHER = 3


def hx(value: int) -> str:
    return f"{value & 0xFF:02X}"


def queue_or_defer(s: dict[str, int], code: int) -> int:
    if s["r60"] != 0:
        s["deferred"] = code
        s["c3"] |= 0x80
        return RESULT_DEFER_WAIT
    s["deferred"] = 0
    s["r70"] = code
    s["r61"] = code
    s["r60"] = 0x81
    return RESULT_SOUND_ONLY


def frame_b4fb(s: dict[str, int]) -> int:
    c3 = s["c3"]
    if c3 >= 5:
        if s["d4"] != 0 or s["d6"] != 0 or s["r70"] != 0x3A:
            return RESULT_WAIT
        return queue_or_defer(s, 0x43)

    s["c4"] = (s["c4"] - 1) & 0xFF
    if s["c4"] != 0:
        return RESULT_WAIT

    s["c4"] = s["reload"]
    s["c3"] = (c3 + 1) & 0xFF
    return queue_or_defer(s, (0x48 - s["c3"]) & 0xFF)


def service_deferred(s: dict[str, int]) -> int:
    if s["deferred"] == 0:
        return 0
    if s["r60"] != 0:
        s["c3"] |= 0x80
        return RESULT_DEFER_WAIT
    code = s["deferred"]
    s["deferred"] = 0
    s["c3"] &= 0x7F
    s["r70"] = code
    s["r61"] = code
    s["r60"] = 0x81
    return RESULT_DEFER_EMIT


def consume_fx(s: dict[str, int]) -> int:
    if (s["r60"] & 0x80) == 0 or s["r61"] == 0 or s["r61"] != s["r70"]:
        return FX_NONE
    code = s["r61"]
    s["r60"] = 0
    s["r61"] = 0
    s["r70"] = 0
    if code == 0x49:
        return FX_OPPONENT
    return FX_OTHER


def state(**overrides: int) -> dict[str, int]:
    s = {
        "d4": 0,
        "d6": 0,
        "c3": 0,
        "c4": 1,
        "reload": 2,
        "r60": 0,
        "r61": 0,
        "r70": 0,
        "deferred": 0,
    }
    s.update(overrides)
    return s


def row(case: str, phase: str, result: int, s: dict[str, int], consumed: int = 0) -> list[str]:
    return [
        case,
        phase,
        hx(result),
        hx(s["d4"]),
        hx(s["d6"]),
        hx(s["c3"]),
        hx(s["c4"]),
        hx(s["reload"]),
        hx(s["r60"]),
        hx(s["r61"]),
        hx(s["r70"]),
        hx(s["deferred"]),
        hx(consumed),
    ]


def main() -> int:
    writer = csv.writer(sys.stdout)
    writer.writerow([
        "case", "phase", "result", "D4", "D6", "03C3", "03C4", "05D2",
        "60", "61", "70", "deferred_fx", "consumed_fx",
    ])

    direct = state(c3=0, c4=1, reload=2)
    result = frame_b4fb(direct)
    writer.writerow(row("direct_B454_entry", "emit_47", result, direct))
    consumed = consume_fx(direct)
    writer.writerow(row("direct_B454_entry", "consume_47", 0, direct, consumed))

    staged = state(c3=1, c4=2, reload=3)
    result = frame_b4fb(staged)
    writer.writerow(row("B457_side_progress", "timer_wait", result, staged))
    result = frame_b4fb(staged)
    writer.writerow(row("B457_side_progress", "emit_46", result, staged))

    wrap = state(c3=2, c4=0, reload=4)
    result = frame_b4fb(wrap)
    writer.writerow(row("zero_timer_wrap", "dec_to_FF", result, wrap))

    final = state(c3=5, c4=7, reload=7, d4=1, r70=0x3A)
    result = frame_b4fb(final)
    writer.writerow(row("final_43_gates", "D4_busy", result, final))
    final["d4"] = 0
    final["d6"] = 1
    result = frame_b4fb(final)
    writer.writerow(row("final_43_gates", "D6_busy", result, final))
    final["d6"] = 0
    final["r70"] = 0x39
    result = frame_b4fb(final)
    writer.writerow(row("final_43_gates", "70_not_3A", result, final))
    final["r70"] = 0x3A
    result = frame_b4fb(final)
    writer.writerow(row("final_43_gates", "emit_43", result, final))

    deferred = state(c3=1, c4=1, reload=2, r60=0x81, r61=0x49, r70=0x49)
    result = frame_b4fb(deferred)
    writer.writerow(row("busy_latch_stage", "defer_46", result, deferred))
    result = service_deferred(deferred)
    writer.writerow(row("busy_latch_stage", "retry_busy", result, deferred))
    consumed = consume_fx(deferred)
    writer.writerow(row("busy_latch_stage", "consume_old_49", 0, deferred, consumed))
    result = service_deferred(deferred)
    writer.writerow(row("busy_latch_stage", "emit_deferred_46", result, deferred))
    consumed = consume_fx(deferred)
    writer.writerow(row("busy_latch_stage", "consume_46", 0, deferred, consumed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
