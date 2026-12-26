#!/usr/bin/env python3
"""Trace v57 contact-FX busy-latch coherence.

v56 wrote $70 even when $60/$61 already held an unconsumed FX event. That
made the sidecar code disagree with the actual consumable event. v57 treats
$60/$61/$70 as one busy latch: if $60 is nonzero, a new FX request is ignored
and $70 keeps matching $61.
"""

import csv
import sys

FX_MAC = 0x48
FX_OPPONENT = 0x49


def queue_fx(version: str, ram: dict[int, int], code: int) -> int:
	if version == "v56_overwrite_70_when_busy":
		ram[0x70] = code
		if ram[0x60] == 0:
			ram[0x61] = code
			ram[0x60] = 0x81
			return 1
		return 0

	if ram[0x60] != 0:
		return 0
	ram[0x70] = code
	ram[0x61] = code
	ram[0x60] = 0x81
	return 1


def consume_fx(ram: dict[int, int]) -> int:
	code = ram[0x61]
	if (ram[0x60] & 0x80) == 0 or code == 0:
		return 0
	ram[0x60] = 0
	ram[0x61] = 0
	ram[0x70] = 0
	return 1 if code == FX_MAC else 2 if code == FX_OPPONENT else 3


def row(version: str, first: int, second: int) -> list[str | int]:
	ram = {0x60: 0, 0x61: 0, 0x70: 0}
	queued_first = queue_fx(version, ram, first)
	before_second = (ram[0x60], ram[0x61], ram[0x70])
	queued_second = queue_fx(version, ram, second)
	after_second = (ram[0x60], ram[0x61], ram[0x70])
	fx = consume_fx(ram)
	coherent = "coherent" if before_second[1] == before_second[2] and after_second[1] == after_second[2] else "mismatch_70"
	return [
		version,
		f"{first:02X}",
		f"{second:02X}",
		queued_first,
		f"{before_second[0]:02X}",
		f"{before_second[1]:02X}",
		f"{before_second[2]:02X}",
		queued_second,
		f"{after_second[0]:02X}",
		f"{after_second[1]:02X}",
		f"{after_second[2]:02X}",
		f"{fx:02X}",
		f"{ram[0x60]:02X}",
		f"{ram[0x61]:02X}",
		f"{ram[0x70]:02X}",
		coherent,
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"first_code",
		"second_code",
		"queued_first",
		"before_second_60",
		"before_second_61",
		"before_second_70",
		"queued_second",
		"after_second_60",
		"after_second_61",
		"after_second_70",
		"consumed_fx",
		"after_consume_60",
		"after_consume_61",
		"after_consume_70",
		"state",
	])
	for version in ["v56_overwrite_70_when_busy", "v57_preserve_busy_latch"]:
		writer.writerow(row(version, FX_MAC, FX_OPPONENT))
		writer.writerow(row(version, FX_OPPONENT, FX_MAC))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
