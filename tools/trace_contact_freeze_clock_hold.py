#!/usr/bin/env python3
"""Emit v43 contact-freeze clock-hold rows.

v40 consumed $0322 to skip normal fight logic, but RoundFlow still ticked the
round clock before the freeze gate. v43 peeks $0322 before RoundFlow, holds
$0301 while freeze is active, then lets $0322 decrement through the existing
contact-freeze frame gate.
"""

import csv
import sys

CONTACT_BYTES = [
	("body", 0x20),
	("head", 0x10),
	("counter", 0x60),
	("star", 0x30),
]


def freeze_from_byte(value: int) -> int:
	v = (value & 0x30) >> 3
	out = v + (v >> 1)
	return 1 if out == 0 else out


def clock_to_frames(minute: int, second: int, frame: int) -> int:
	return ((minute * 60) + second) * 60 + frame


def frames_to_clock(total: int) -> tuple[int, int, int]:
	if total < 0:
		total = 0
	minute = total // 3600
	rem = total % 3600
	second = rem // 60
	frame = rem % 60
	return minute, second, frame


def emit_rows(writer: csv.writer, kind: str, contact_byte: int) -> None:
	freeze = freeze_from_byte(contact_byte)
	clock = clock_to_frames(2, 59, 30)
	frame = 0
	while True:
		before_freeze = freeze
		before_clock = clock
		hold_clock = 1 if before_freeze != 0 else 0
		clock_temp_stop = hold_clock
		if hold_clock == 0:
			clock -= 1
		if freeze != 0:
			freeze -= 1
		bm, bs, bf = frames_to_clock(before_clock)
		am, asec, af = frames_to_clock(clock)
		writer.writerow([
			kind,
			f"{contact_byte:02X}",
			frame,
			before_freeze,
			freeze,
			clock_temp_stop,
			hold_clock,
			f"{bm}:{bs:02d}:{bf:02d}",
			f"{am}:{asec:02d}:{af:02d}",
			"freeze_holds_clock" if hold_clock else "normal_clock_tick",
		])
		frame += 1
		if hold_clock == 0:
			break


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"hit_kind",
		"contact_byte",
		"frame",
		"0322_before",
		"0322_after",
		"0301_clock_temp_stop",
		"hold_clock",
		"clock_before",
		"clock_after",
		"event",
	])
	for kind, contact_byte in CONTACT_BYTES:
		emit_rows(writer, kind, contact_byte)
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
