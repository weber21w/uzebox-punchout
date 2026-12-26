#!/usr/bin/env python3
"""Trace v48 normal contact-FX latch clearing.

v41/v42 consumed $60/$61 but left $70 carrying the last contact FX code.
v47 cleared $70 only during round-lock cleanup. v48 clears $70 during the
normal one-shot consume path too, so active fight frames do not retain stale
contact FX state after the sound/visual event has fired.
"""

import csv
import sys


def consume(version: str, code: int) -> list[str | int]:
	ram60 = 0x81
	ram61 = code
	ram70 = code
	before = (ram60, ram61, ram70)
	fx = 0
	if (ram60 & 0x80) != 0 and ram61 != 0:
		fx = 1 if ram61 == 0x48 else 2 if ram61 == 0x49 else 3
		ram60 = 0
		ram61 = 0
		if version == "v48_clear_full_latch":
			ram70 = 0
	after = (ram60, ram61, ram70)
	state = "clear" if after == (0, 0, 0) else "stale_70"
	return [
		version,
		f"{code:02X}",
		f"{before[0]:02X}",
		f"{before[1]:02X}",
		f"{before[2]:02X}",
		f"{fx:02X}",
		f"{after[0]:02X}",
		f"{after[1]:02X}",
		f"{after[2]:02X}",
		state,
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"fx_code",
		"before_60",
		"before_61",
		"before_70",
		"fx",
		"after_60",
		"after_61",
		"after_70",
		"state",
	])
	for version in ["v47_stale_70_after_consume", "v48_clear_full_latch"]:
		for code in [0x48, 0x49]:
			writer.writerow(consume(version, code))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
