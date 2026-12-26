#!/usr/bin/env python3
"""Trace v62 round-lock ClearFx cleanup.

v61's ClearFx round-lock cleanup only cleared some malformed $60/$61/$70
states. v62 treats any nonzero $60 or $61 as malformed FX latch state to clear,
and clears orphan known FX sidecars in $70 while preserving non-FX $70 debug
codes such as $3A/$47.
"""

import csv
import sys

KNOWN_FX = {0x48, 0x49}

CASES = [
	("idle", 0x00, 0x00, 0x00),
	("valid_mac", 0x81, 0x48, 0x48),
	("valid_opponent", 0x81, 0x49, 0x49),
	("orphan_latch_only", 0x01, 0x00, 0x00),
	("orphan_code_only", 0x00, 0x48, 0x00),
	("orphan_known_70", 0x00, 0x00, 0x49),
	("debug_70_wait", 0x00, 0x00, 0x3A),
	("debug_70_countdown", 0x00, 0x00, 0x47),
]


def clear_fx_v61(latch: int, code: int, code70: int) -> tuple[int, int, int, int]:
	if (((latch & 0x80) == 0 or code == 0) and code70 == 0):
		return latch, code, code70, 0
	return 0, 0, 0, 1


def clear_fx_v62(latch: int, code: int, code70: int) -> tuple[int, int, int, int]:
	if latch == 0 and code == 0 and code70 not in KNOWN_FX:
		return latch, code, code70, 0
	return 0, 0, 0, 1


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"before_60",
		"before_61",
		"before_70",
		"v61_after_60",
		"v61_after_61",
		"v61_after_70",
		"v61_changed",
		"v62_after_60",
		"v62_after_61",
		"v62_after_70",
		"v62_changed",
	])
	for name, latch, code, code70 in CASES:
		v61 = clear_fx_v61(latch, code, code70)
		v62 = clear_fx_v62(latch, code, code70)
		writer.writerow([
			name,
			f"{latch:02X}",
			f"{code:02X}",
			f"{code70:02X}",
			f"{v61[0]:02X}",
			f"{v61[1]:02X}",
			f"{v61[2]:02X}",
			v61[3],
			f"{v62[0]:02X}",
			f"{v62[1]:02X}",
			f"{v62[2]:02X}",
			v62[3],
		])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
