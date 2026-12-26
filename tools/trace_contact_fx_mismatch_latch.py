#!/usr/bin/env python3
"""Trace v59 contact-FX mismatched latch cleanup.

v58 cleared orphan/incomplete $60/$61/$70 states, but an armed latch with
$61 and $70 disagreeing could still emit the $61 FX while $70 described a
separate stale event. v59 treats that mismatch as stale cleanup: no FX is
emitted and the full latch is cleared.
"""

import csv
import sys

FX_NONE = 0
FX_MAC_HIT = 1
FX_OPPONENT_HIT = 2
FX_OTHER = 3
RESULT_IDLE = 0
RESULT_FX_CLEAR = 8
RESULT_FX_STALE_CLEAR = 13


def fx_for_code(code: int) -> int:
	if code == 0x48:
		return FX_MAC_HIT
	if code == 0x49:
		return FX_OPPONENT_HIT
	return FX_OTHER


def consume(version: str, ram60: int, ram61: int, ram70: int) -> list[str | int]:
	before = (ram60, ram61, ram70)
	result = RESULT_IDLE
	fx = FX_NONE

	if version == "v58_consume_by_61_only":
		if (ram60 & 0x80) == 0 or ram61 == 0:
			if ram60 != 0 or ram61 != 0 or ram70 != 0:
				ram60 = 0
				ram61 = 0
				ram70 = 0
				result = RESULT_FX_STALE_CLEAR
		else:
			fx = fx_for_code(ram61)
			ram60 = 0
			ram61 = 0
			ram70 = 0
			result = RESULT_FX_CLEAR
	else:
		if (ram60 & 0x80) == 0 or ram61 == 0 or ram70 != ram61:
			if ram60 != 0 or ram61 != 0 or ram70 != 0:
				ram60 = 0
				ram61 = 0
				ram70 = 0
				result = RESULT_FX_STALE_CLEAR
		else:
			fx = fx_for_code(ram61)
			ram60 = 0
			ram61 = 0
			ram70 = 0
			result = RESULT_FX_CLEAR

	state = "valid_fx" if fx != FX_NONE else "stale_clear" if result == RESULT_FX_STALE_CLEAR else "idle"
	return [
		version,
		f"{before[0]:02X}",
		f"{before[1]:02X}",
		f"{before[2]:02X}",
		f"{fx:02X}",
		f"{result:02X}",
		f"{ram60:02X}",
		f"{ram61:02X}",
		f"{ram70:02X}",
		state,
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"before_60",
		"before_61",
		"before_70",
		"fx",
		"result",
		"after_60",
		"after_61",
		"after_70",
		"state",
	])
	cases = [
		(0x81, 0x48, 0x48),  # valid Mac-hit FX
		(0x81, 0x49, 0x49),  # valid opponent-hit FX
		(0x81, 0x48, 0x49),  # armed mismatch: $61 Mac, $70 opponent
		(0x81, 0x49, 0x48),  # armed mismatch: $61 opponent, $70 Mac
		(0x81, 0x50, 0x49),  # armed mismatch with unknown consumable code
		(0x00, 0x48, 0x49),  # orphan mismatch, already handled by v58
	]
	for version in ["v58_consume_by_61_only", "v59_require_61_70_match"]:
		for ram60, ram61, ram70 in cases:
			writer.writerow(consume(version, ram60, ram61, ram70))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
