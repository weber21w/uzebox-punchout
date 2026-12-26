#!/usr/bin/env python3
"""Trace v64 dropped contact-FX kind reporting."""

import csv

FX_MAC_CODE = 0x48
FX_OPPONENT_CODE = 0x49
FX_NONE = 0x00
FX_MAC_HIT = 0x01
FX_OPPONENT_HIT = 0x02
FX_OTHER = 0x03
FX_BUSY_DROP = 0x04


def fx_for_code(code: int) -> int:
	if code == FX_MAC_CODE:
		return FX_MAC_HIT
	if code == FX_OPPONENT_CODE:
		return FX_OPPONENT_HIT
	return FX_OTHER


def queue_busy_drop(code: int) -> tuple[int, int]:
	return FX_BUSY_DROP, fx_for_code(code)


def row(name: str, code: int) -> list[str | int]:
	last_fx, last_fx_drop = queue_busy_drop(code)
	return [
		name,
		f"{code:02X}",
		f"{last_fx:02X}",
		f"{last_fx_drop:02X}",
		"drop_kind_recorded" if last_fx == FX_BUSY_DROP and last_fx_drop == fx_for_code(code) else "unexpected",
	]


def main() -> int:
	writer = csv.writer(__import__("sys").stdout)
	writer.writerow(["dropped_request", "code", "dbg_fx", "dbg_fx_drop", "state"])
	writer.writerow(row("mac_hit", FX_MAC_CODE))
	writer.writerow(row("opponent_hit", FX_OPPONENT_CODE))
	writer.writerow(row("other_fx", 0x55))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
