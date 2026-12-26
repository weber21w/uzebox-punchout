#!/usr/bin/env python3
"""Trace v58 contact-FX orphan latch cleanup.

v57 made the queue side treat $60/$61/$70 as a coherent busy latch, but the
consume side still ignored malformed states such as $60=$00,$61=$48,$70=$48.
v58 clears those stale/orphan sidecar bytes without emitting any FX.
"""

import csv
import sys

FX_NONE = 0
FX_MAC_HIT = 1
FX_OPPONENT_HIT = 2
FX_OTHER = 3
RESULT_IDLE = 0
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

	if (ram60 & 0x80) == 0 or ram61 == 0:
		if version == "v58_clear_orphan_latch" and (ram60 != 0 or ram61 != 0 or ram70 != 0):
			ram60 = 0
			ram61 = 0
			ram70 = 0
			result = RESULT_FX_STALE_CLEAR
	else:
		fx = fx_for_code(ram61)
		ram60 = 0
		ram61 = 0
		ram70 = 0

	state = "clear" if (ram60, ram61, ram70) == (0, 0, 0) else "stale_orphan"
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
		(0x00, 0x48, 0x48),  # orphan Mac-hit sidecar
		(0x00, 0x00, 0x49),  # orphan $70 only
		(0x01, 0x49, 0x49),  # malformed latch, not armed
		(0x81, 0x00, 0x49),  # armed byte without consumable code
		(0x81, 0x48, 0x48),  # valid Mac-hit FX
		(0x81, 0x49, 0x49),  # valid opponent-hit FX
	]
	for version in ["v57_leave_orphan_latch", "v58_clear_orphan_latch"]:
		for ram60, ram61, ram70 in cases:
			writer.writerow(consume(version, ram60, ram61, ram70))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
