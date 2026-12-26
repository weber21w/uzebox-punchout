#!/usr/bin/env python3
"""Trace v60 $70 wait-path guard for contact FX latches.

v59 made the contact FX consumer require $61 and $70 to match, but the
translated $B457 wait path still wrote transient animation/debug codes directly
to $70. If an FX latch was already armed, that wait write could corrupt $70 and
make a valid pending FX event clear as stale. v60 lets $B457 update $70 only
when the one-shot FX latch is idle.
"""

import csv
import sys

FX_NONE = 0
FX_MAC_HIT = 1
FX_OPPONENT_HIT = 2
FX_OTHER = 3
RESULT_FX_CLEAR = 8
RESULT_FX_STALE_CLEAR = 13


def fx_for_code(code: int) -> int:
	if code == 0x48:
		return FX_MAC_HIT
	if code == 0x49:
		return FX_OPPONENT_HIT
	return FX_OTHER


def b457_wait_write(version: str, ram60: int, ram61: int, ram70: int, debug70: int) -> tuple[int, int, int, str]:
	if version == "v59_direct_70_write":
		ram70 = debug70
		return ram60, ram61, ram70, "wrote_debug70"
	if ram60 != 0:
		return ram60, ram61, ram70, "preserved_fx_latch70"
	ram70 = debug70
	return ram60, ram61, ram70, "wrote_debug70"


def consume(ram60: int, ram61: int, ram70: int) -> tuple[int, int, int, int, int]:
	if (ram60 & 0x80) == 0 or ram61 == 0 or ram70 != ram61:
		if ram60 != 0 or ram61 != 0 or ram70 != 0:
			return FX_NONE, RESULT_FX_STALE_CLEAR, 0, 0, 0
		return FX_NONE, 0, ram60, ram61, ram70
	return fx_for_code(ram61), RESULT_FX_CLEAR, 0, 0, 0


def row(version: str, name: str, ram60: int, ram61: int, ram70: int, debug70: int) -> list[str | int]:
	before = (ram60, ram61, ram70)
	ram60, ram61, ram70, write_state = b457_wait_write(version, ram60, ram61, ram70, debug70)
	after_wait = (ram60, ram61, ram70)
	fx, result, ram60, ram61, ram70 = consume(ram60, ram61, ram70)
	if fx == FX_MAC_HIT:
		state = "mac_fx_delivered"
	elif fx == FX_OPPONENT_HIT:
		state = "opponent_fx_delivered"
	elif result == RESULT_FX_STALE_CLEAR:
		state = "stale_clear_no_fx"
	else:
		state = "idle"
	return [
		version,
		name,
		f"{before[0]:02X}", f"{before[1]:02X}", f"{before[2]:02X}",
		f"{debug70:02X}",
		write_state,
		f"{after_wait[0]:02X}", f"{after_wait[1]:02X}", f"{after_wait[2]:02X}",
		f"{fx:02X}",
		f"{result:02X}",
		f"{ram60:02X}", f"{ram61:02X}", f"{ram70:02X}",
		state,
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"scenario",
		"before_60",
		"before_61",
		"before_70",
		"wait_debug70",
		"wait_write_state",
		"after_wait_60",
		"after_wait_61",
		"after_wait_70",
		"fx",
		"consume_result",
		"after_consume_60",
		"after_consume_61",
		"after_consume_70",
		"state",
	])
	scenarios = [
		("armed_mac_fx_then_wait_code_47", 0x81, 0x48, 0x48, 0x47),
		("armed_opponent_fx_then_wait_code_3a", 0x81, 0x49, 0x49, 0x3A),
		("idle_debug70_write", 0x00, 0x00, 0x00, 0x47),
	]
	for version in ["v59_direct_70_write", "v60_guard_70_when_fx_busy"]:
		for scenario in scenarios:
			writer.writerow(row(version, *scenario))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
