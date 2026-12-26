#!/usr/bin/env python3
"""Trace v79 $B457 completion guard against pending selector requests.

The translated $B457 completion forces $36=$02.  If another low-bit selector
request is still pending in $36, completion is now held for another late-frame
pass instead of overwriting the request.
"""

import csv
import sys

WRITE36 = 0x02
WAIT = 0x01
B457_SELECTOR_BUSY_WAIT = 0x15


def selector_low_request_is_pending(flags36: int) -> bool:
    return (flags36 & 0x80) == 0 and (flags36 & 0x0F) != 0


def frame_b457_v78(ram: dict[str, int]) -> int:
    if ram.get("CF", 0) == 0 or ram.get("03C3", 0) == 0:
        return 0
    if ram.get("03C3", 0) == 1:
        ram["03C3"] = 0
        ram["36"] = 0x02
        ram["0322"] = 0x06
        ram["60"] = 0x81
        ram["61"] = 0x48
        ram["70"] = 0x48
        return WRITE36
    ram["03C3"] = ram.get("03C3", 0) - 1
    return WAIT


def frame_b457_v79(ram: dict[str, int]) -> int:
    if ram.get("CF", 0) == 0 or ram.get("03C3", 0) == 0:
        return 0
    if ram.get("03C3", 0) == 1 and selector_low_request_is_pending(ram.get("36", 0)):
        return B457_SELECTOR_BUSY_WAIT
    return frame_b457_v78(ram)


def run_case(name: str, flags36: int) -> list[str]:
    ram78 = {"CF": 1, "03C3": 1, "36": flags36}
    ram79 = {"CF": 1, "03C3": 1, "36": flags36}
    r78 = frame_b457_v78(ram78)
    r79 = frame_b457_v79(ram79)
    return [
        name,
        f"{flags36:02X}",
        f"{r78:02X}", f"{ram78.get('36', 0):02X}", f"{ram78.get('03C3', 0):02X}",
        f"{r79:02X}", f"{ram79.get('36', 0):02X}", f"{ram79.get('03C3', 0):02X}",
    ]


def main() -> int:
    writer = csv.writer(sys.stdout)
    writer.writerow([
        "case", "initial_36",
        "v78_result", "v78_36", "v78_03c3",
        "v79_result", "v79_36", "v79_03c3",
    ])
    for row in [
        run_case("idle_selector_allows_completion", 0x00),
        run_case("pending_whiff_held", 0x08),
        run_case("pending_hit_held", 0x02),
        run_case("locked_selector_allows_completion", 0x80),
        run_case("locked_hit_selector_allows_completion", 0x82),
    ]:
        writer.writerow(row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
