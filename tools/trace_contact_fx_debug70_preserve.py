#!/usr/bin/env python3
"""Trace v61 preservation of non-FX $70 contact wait/debug codes.

v60 guarded $70 against wait-path writes while an FX latch was armed, but the
FX consumer still cleared any idle $70-only value as stale.  That erased the
translated $B457 wait/debug code before final render/debug capture.  v61 keeps
non-FX $70 debug values when $60/$61 are idle, while still clearing orphan FX
sidecars such as $70=$48/$49.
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


def known_fx_code(code: int) -> bool:
	return code in (0x48, 0x49)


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

	if (ram60 & 0x80) == 0 or ram61 == 0 or ram70 != ram61:
		clear = False
		if version == "v60_clear_any_70_only":
			clear = ram60 != 0 or ram61 != 0 or ram70 != 0
		else:
			clear = ram60 != 0 or ram61 != 0 or known_fx_code(ram70)
		if clear:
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

	if fx == FX_MAC_HIT:
		state = "mac_fx_delivered"
	elif fx == FX_OPPONENT_HIT:
		state = "opponent_fx_delivered"
	elif result == RESULT_FX_STALE_CLEAR:
		state = "stale_clear"
	elif before[2] != 0 and ram70 == before[2]:
		state = "debug70_preserved"
	else:
		state = "idle"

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
		(0x00, 0x00, 0x3A),  # $B457 wait/debug code
		(0x00, 0x00, 0x47),  # $B457 late wait/debug code
		(0x00, 0x00, 0x49),  # orphan opponent-hit FX sidecar
		(0x00, 0x48, 0x48),  # orphan Mac-hit sidecar
		(0x81, 0x48, 0x48),  # valid Mac-hit FX
		(0x81, 0x49, 0x49),  # valid opponent-hit FX
	]
	for version in ["v60_clear_any_70_only", "v61_preserve_debug70_only"]:
		for ram60, ram61, ram70 in cases:
			writer.writerow(consume(version, ram60, ram61, ram70))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
