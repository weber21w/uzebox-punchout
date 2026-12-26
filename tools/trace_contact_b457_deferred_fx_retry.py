#!/usr/bin/env python3
"""Trace v89 ROM-style deferred $B457 FX retry behind a busy $60 latch."""

import csv
import sys

FX_MAC_CODE = 0x48
FX_OPP_CODE = 0x49
FX_NONE = 0
FX_MAC = 1
FX_OPP = 2
RESULT_WRITE36 = 0x02
RESULT_DEFER_WAIT = 0x1C
RESULT_DEFER_EMIT = 0x1D


def consume_fx(s: dict[str, int]) -> int:
    if (s["r60"] & 0x80) == 0 or s["r61"] == 0 or s["r61"] != s["r70"]:
        return FX_NONE
    code = s["r61"]
    s["r60"] = 0
    s["r61"] = 0
    s["r70"] = 0
    return FX_MAC if code == FX_MAC_CODE else FX_OPP if code == FX_OPP_CODE else 3


def complete_v88(s: dict[str, int]) -> int:
    # v88 preserves the existing latch but permanently busy-drops the new $48.
    s["flags36"] = 0x02
    if s["r60"] == 0:
        s["r70"] = FX_MAC_CODE
        s["r61"] = FX_MAC_CODE
        s["r60"] = 0x81
    else:
        s["busy_drop"] = FX_MAC
    s["c3"] = 0
    return RESULT_WRITE36


def complete_v89(s: dict[str, int]) -> int:
    # v89 mirrors $B526-$B52B without overwriting the older coherent latch.
    s["flags36"] = 0x02
    if s["r60"] == 0:
        s["r70"] = FX_MAC_CODE
        s["r61"] = FX_MAC_CODE
        s["r60"] = 0x81
    else:
        s["deferred"] = FX_MAC_CODE
        s["c3"] |= 0x80
    return RESULT_WRITE36


def service_v89(s: dict[str, int]) -> int:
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


def hx(value: int) -> str:
    return f"{value:02X}"


def snapshot(name: str, phase: str, result: int, s: dict[str, int], consumed: int = 0) -> list[str | int]:
    return [
        name,
        phase,
        hx(result),
        hx(s["r60"]),
        hx(s["r61"]),
        hx(s["r70"]),
        hx(s["c3"]),
        hx(s["deferred"]),
        hx(s["busy_drop"]),
        hx(consumed),
        hx(s["flags36"]),
    ]


def initial(busy: bool) -> dict[str, int]:
    return {
        "r60": 0x81 if busy else 0,
        "r61": FX_OPP_CODE if busy else 0,
        "r70": FX_OPP_CODE if busy else 0,
        "c3": 0,
        "deferred": 0,
        "busy_drop": 0,
        "flags36": 0,
    }


def main() -> int:
    writer = csv.writer(sys.stdout)
    writer.writerow([
        "case", "phase", "result", "60", "61", "70", "03C3",
        "deferred_fx", "busy_drop_fx", "consumed_fx", "36",
    ])

    idle = initial(False)
    result = complete_v89(idle)
    writer.writerow(snapshot("idle_latch_v89", "complete", result, idle))
    consumed = consume_fx(idle)
    writer.writerow(snapshot("idle_latch_v89", "consume_new", 0, idle, consumed))

    old = initial(True)
    result = complete_v88(old)
    writer.writerow(snapshot("busy_latch_v88", "complete_drop", result, old))
    consumed = consume_fx(old)
    writer.writerow(snapshot("busy_latch_v88", "consume_old", 0, old, consumed))
    writer.writerow(snapshot("busy_latch_v88", "no_retry", 0, old))

    new = initial(True)
    result = complete_v89(new)
    writer.writerow(snapshot("busy_latch_v89", "complete_defer", result, new))
    result = service_v89(new)
    writer.writerow(snapshot("busy_latch_v89", "freeze_service_busy", result, new))
    consumed = consume_fx(new)
    writer.writerow(snapshot("busy_latch_v89", "consume_old", 0, new, consumed))
    result = service_v89(new)
    writer.writerow(snapshot("busy_latch_v89", "freeze_service_emit", result, new))
    consumed = consume_fx(new)
    writer.writerow(snapshot("busy_latch_v89", "consume_deferred", 0, new, consumed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
