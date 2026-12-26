#!/usr/bin/env python3
"""Trace v65 ClearFx result classification.

v64 round-lock ClearFx reported every cleanup as FX_CLEAR. v65 keeps the same
RAM cleanup behavior, but reports malformed/stale FX latch cleanup as
FX_STALE_CLEAR while preserving FX_CLEAR for a valid pending one-shot latch.
"""

import csv
import sys

KNOWN_FX = {0x48, 0x49}
FX_CLEAR = 8
FX_STALE_CLEAR = 13
IDLE = 0

CASES = [
	("idle", 0x00, 0x00, 0x00),
	("debug70_wait", 0x00, 0x00, 0x3A),
	("valid_mac", 0x81, 0x48, 0x48),
	("valid_opponent", 0x81, 0x49, 0x49),
	("valid_other", 0x81, 0x55, 0x55),
	("orphan_latch_only", 0x01, 0x00, 0x00),
	("orphan_code_only", 0x00, 0x48, 0x00),
	("orphan_known70", 0x00, 0x00, 0x49),
	("mismatch_mac_to_opponent", 0x81, 0x48, 0x49),
	("mismatch_opponent_to_mac", 0x81, 0x49, 0x48),
]


def clear_needed(latch: int, code: int, code70: int) -> bool:
	return not (latch == 0 and code == 0 and code70 not in KNOWN_FX)


def valid_latch(latch: int, code: int, code70: int) -> bool:
	return (latch & 0x80) != 0 and code != 0 and code70 == code


def clear_fx_v64(latch: int, code: int, code70: int) -> tuple[int, int, int, int, int]:
	if not clear_needed(latch, code, code70):
		return latch, code, code70, 0, IDLE
	return 0, 0, 0, 1, FX_CLEAR


def clear_fx_v65(latch: int, code: int, code70: int) -> tuple[int, int, int, int, int]:
	if not clear_needed(latch, code, code70):
		return latch, code, code70, 0, IDLE
	result = FX_CLEAR if valid_latch(latch, code, code70) else FX_STALE_CLEAR
	return 0, 0, 0, 1, result


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"before_60",
		"before_61",
		"before_70",
		"v64_after_60",
		"v64_after_61",
		"v64_after_70",
		"v64_changed",
		"v64_result",
		"v65_after_60",
		"v65_after_61",
		"v65_after_70",
		"v65_changed",
		"v65_result",
	])
	for name, latch, code, code70 in CASES:
		v64 = clear_fx_v64(latch, code, code70)
		v65 = clear_fx_v65(latch, code, code70)
		writer.writerow([
			name,
			f"{latch:02X}",
			f"{code:02X}",
			f"{code70:02X}",
			f"{v64[0]:02X}",
			f"{v64[1]:02X}",
			f"{v64[2]:02X}",
			v64[3],
			f"{v64[4]:02X}",
			f"{v65[0]:02X}",
			f"{v65[1]:02X}",
			f"{v65[2]:02X}",
			v65[3],
			f"{v65[4]:02X}",
		])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
