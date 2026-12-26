#!/usr/bin/env python3
"""Trace v64 contact-FX busy-drop reporting.

The latch behavior stays v57-style: a nonzero $60 makes $60/$61/$70 a busy
one-shot FX latch and a second request is ignored. v62 exposed that ignored
request as PO_CONTACT_FX_BUSY_DROP through dbg_contact_fx. v64 keeps that
immediate result, but dbg_contact_fx_drop now records the actual dropped FX
kind so the debug row shows whether the lost request was Mac-hit or opponent-hit
FX.
"""

import csv
import sys

FX_MAC_CODE = 0x48
FX_OPPONENT_CODE = 0x49
FX_NONE = 0x00
FX_MAC_HIT = 0x01
FX_OPPONENT_HIT = 0x02
FX_BUSY_DROP = 0x04


def fx_for_code(code: int) -> int:
	if code == FX_MAC_CODE:
		return FX_MAC_HIT
	if code == FX_OPPONENT_CODE:
		return FX_OPPONENT_HIT
	return FX_NONE


def queue_fx(ram: dict[int, int], code: int, last_fx: int, last_fx_drop: int) -> tuple[int, int, int]:
	if ram[0x60] != 0:
		return 0, FX_BUSY_DROP, fx_for_code(code)
	ram[0x70] = code
	ram[0x61] = code
	ram[0x60] = 0x81
	return 1, last_fx, last_fx_drop


def row(first_name: str, first_code: int, second_name: str, second_code: int) -> list[str | int]:
	ram = {0x60: 0, 0x61: 0, 0x70: 0}
	last_fx = FX_NONE
	last_fx_drop = FX_NONE
	queued_first, last_fx, last_fx_drop = queue_fx(ram, first_code, last_fx, last_fx_drop)
	before_second = (ram[0x60], ram[0x61], ram[0x70], last_fx, last_fx_drop)
	queued_second, last_fx, last_fx_drop = queue_fx(ram, second_code, last_fx, last_fx_drop)
	after_second = (ram[0x60], ram[0x61], ram[0x70], last_fx, last_fx_drop)
	expected_drop = fx_for_code(second_code)
	return [
		first_name,
		f"{first_code:02X}",
		second_name,
		f"{second_code:02X}",
		queued_first,
		f"{before_second[0]:02X}",
		f"{before_second[1]:02X}",
		f"{before_second[2]:02X}",
		f"{before_second[3]:02X}",
		f"{before_second[4]:02X}",
		queued_second,
		f"{after_second[0]:02X}",
		f"{after_second[1]:02X}",
		f"{after_second[2]:02X}",
		f"{after_second[3]:02X}",
		f"{after_second[4]:02X}",
		"busy_drop_code_reported" if queued_second == 0 and last_fx == FX_BUSY_DROP and last_fx_drop == expected_drop else "unexpected",
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"first_request",
		"first_code",
		"second_request",
		"second_code",
		"queued_first",
		"before_second_60",
		"before_second_61",
		"before_second_70",
		"before_second_dbg_fx",
		"before_second_dbg_fx_drop",
		"queued_second",
		"after_second_60",
		"after_second_61",
		"after_second_70",
		"after_second_dbg_fx",
		"after_second_dbg_fx_drop",
		"state",
	])
	writer.writerow(row("mac_hit", FX_MAC_CODE, "opponent_hit", FX_OPPONENT_CODE))
	writer.writerow(row("opponent_hit", FX_OPPONENT_CODE, "mac_hit", FX_MAC_CODE))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
