#!/usr/bin/env python3
"""Emit v40 contact-freeze gate rows.

The C side now consumes the $0322 freeze byte that the translated $B457 path
writes. This trace mirrors the intended frame-level gate: while $0322 is
nonzero, normal Mac/opponent/script/contact resolution is skipped and $0322 is
decremented once per frame.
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


def emit_rows(writer: csv.writer, kind: str, contact_byte: int) -> None:
	freeze = freeze_from_byte(contact_byte)
	frame = 0
	while True:
		before = freeze
		skip_logic = 1 if before != 0 else 0
		if freeze != 0:
			freeze -= 1
		writer.writerow([
			kind,
			f"{contact_byte:02X}",
			frame,
			before,
			freeze,
			skip_logic,
			"freeze_tick" if skip_logic else "normal_logic",
		])
		frame += 1
		if skip_logic == 0:
			break


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"hit_kind",
		"contact_byte",
		"freeze_frame",
		"0322_before",
		"0322_after",
		"skip_normal_logic",
		"event",
	])
	for kind, contact_byte in CONTACT_BYTES:
		emit_rows(writer, kind, contact_byte)
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
