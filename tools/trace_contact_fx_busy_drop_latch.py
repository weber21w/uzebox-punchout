#!/usr/bin/env python3
"""Trace v64 separate contact-FX busy-drop latch.

v62 made QueueFxRequest() report PO_CONTACT_FX_BUSY_DROP through last_fx, but
same-frame ConsumeFx() could overwrite last_fx with the event that was already
armed in $60/$61/$70. v63 kept a separate per-frame last_fx_drop field. v64
makes that latch record the actual dropped FX kind instead of just repeating the
generic busy-drop marker.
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


def queue_fx_v62_v63(ram: dict[int, int], code: int, last_fx: int, last_fx_drop: int) -> tuple[int, int, int]:
	if ram[0x60] != 0:
		return 0, FX_BUSY_DROP, FX_BUSY_DROP
	ram[0x70] = code
	ram[0x61] = code
	ram[0x60] = 0x81
	return 1, FX_NONE, last_fx_drop


def queue_fx_v64(ram: dict[int, int], code: int, last_fx: int, last_fx_drop: int) -> tuple[int, int, int]:
	if ram[0x60] != 0:
		return 0, FX_BUSY_DROP, fx_for_code(code)
	ram[0x70] = code
	ram[0x61] = code
	ram[0x60] = 0x81
	return 1, FX_NONE, last_fx_drop


def consume_fx(ram: dict[int, int], last_fx: int) -> int:
	latch = ram[0x60]
	code = ram[0x61]
	code70 = ram[0x70]
	if (latch & 0x80) == 0 or code == 0 or code70 != code:
		return FX_NONE
	last_fx = fx_for_code(code)
	ram[0x60] = 0
	ram[0x61] = 0
	ram[0x70] = 0
	return last_fx


def row(first_name: str, first_code: int, second_name: str, second_code: int) -> list[str | int]:
	ram_v63 = {0x60: 0, 0x61: 0, 0x70: 0}
	ram_v64 = {0x60: 0, 0x61: 0, 0x70: 0}
	v63_last_fx = FX_NONE
	v63_last_fx_drop = FX_NONE
	v64_last_fx = FX_NONE
	v64_last_fx_drop = FX_NONE

	_, v63_last_fx, v63_last_fx_drop = queue_fx_v62_v63(ram_v63, first_code, v63_last_fx, v63_last_fx_drop)
	_, v64_last_fx, v64_last_fx_drop = queue_fx_v64(ram_v64, first_code, v64_last_fx, v64_last_fx_drop)

	queued_second_v63, v63_last_fx, v63_last_fx_drop = queue_fx_v62_v63(ram_v63, second_code, v63_last_fx, v63_last_fx_drop)
	queued_second_v64, v64_last_fx, v64_last_fx_drop = queue_fx_v64(ram_v64, second_code, v64_last_fx, v64_last_fx_drop)

	v63_last_fx = consume_fx(ram_v63, v63_last_fx)
	v64_last_fx = consume_fx(ram_v64, v64_last_fx)
	expected_drop = fx_for_code(second_code)

	return [
		first_name,
		f"{first_code:02X}",
		second_name,
		f"{second_code:02X}",
		queued_second_v63,
		f"{v63_last_fx:02X}",
		f"{v63_last_fx_drop:02X}",
		"generic_drop" if v63_last_fx_drop == FX_BUSY_DROP else "unexpected",
		queued_second_v64,
		f"{v64_last_fx:02X}",
		f"{v64_last_fx_drop:02X}",
		"drop_kind_visible" if v64_last_fx_drop == expected_drop else "unexpected",
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"first_request",
		"first_code",
		"second_request",
		"second_code",
		"v63_second_queued",
		"v63_dbg_fx_after_consume",
		"v63_dbg_fx_drop_after_consume",
		"v63_state",
		"v64_second_queued",
		"v64_dbg_fx_after_consume",
		"v64_dbg_fx_drop_after_consume",
		"v64_state",
	])
	writer.writerow(row("mac_hit", FX_MAC_CODE, "opponent_hit", FX_OPPONENT_CODE))
	writer.writerow(row("opponent_hit", FX_OPPONENT_CODE, "mac_hit", FX_MAC_CODE))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
