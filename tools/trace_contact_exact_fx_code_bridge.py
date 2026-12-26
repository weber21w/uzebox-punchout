#!/usr/bin/env python3
"""Trace v91 exact $43-$49 contact-FX code preservation into the core bridge."""

import csv
import sys

FX_NONE = 0
FX_MAC = 1
FX_OPPONENT = 2
FX_OTHER = 3
KNOWN_CODES = range(0x43, 0x4A)


def fx_for_code(code: int) -> int:
    if code == 0x48:
        return FX_MAC
    if code == 0x49:
        return FX_OPPONENT
    return FX_OTHER


def consume(code: int) -> tuple[int, int, int, int, int]:
    r60 = 0x81
    r61 = code
    r70 = code
    valid = (r60 & 0x80) != 0 and r61 != 0 and r61 == r70
    if not valid:
        return FX_NONE, 0, 0, 0, 0

    fx = fx_for_code(code)
    exact_code = code
    sound_id = exact_code
    flash = 3 if fx == FX_MAC else 0
    shake = 5 if fx == FX_OPPONENT else 0
    return fx, exact_code, sound_id, flash, shake


def stale_code70_clear(code: int) -> int:
    # Mirrors ContactFxCodeIsKnown() used by invalid-latch cleanup.
    return 1 if code in KNOWN_CODES else 0


def main() -> int:
    writer = csv.writer(sys.stdout)
    writer.writerow([
        "request_code", "fx_category", "last_fx_code", "core_sound_id",
        "screen_flash", "camera_shake", "orphan_70_recognized",
    ])
    for code in KNOWN_CODES:
        fx, exact, sound, flash, shake = consume(code)
        writer.writerow([
            f"{code:02X}", f"{fx:02X}", f"{exact:02X}", f"{sound:02X}",
            f"{flash:02X}", f"{shake:02X}", f"{stale_code70_clear(code):02X}",
        ])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
