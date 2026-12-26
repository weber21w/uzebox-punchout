#!/usr/bin/env python3
"""Trace v51 contact-byte flag refresh for consecutive Mac hits.

Before v51, $03CB was set for a counter-hit contact byte ($60), but the
translated completion path only wrote $03CB when the new byte's bit 6 was set.
A later body/head/star hit could therefore inherit the stale counter flag.
v51 writes both $03C5 and $03CB from every completed contact byte.
"""

import csv
import sys

HITS = [
	("counter", 0x60),
	("body", 0x20),
	("head", 0x10),
	("star", 0x30),
]


def apply_contact(version: str, c5: int, cb: int, contact_byte: int) -> tuple[int, int, str]:
	before_cb = cb
	c5 = (contact_byte >> 5) & 1
	if version == "v50_stale_03cb":
		if (contact_byte >> 6) & 1:
			cb = 1
	else:
		cb = (contact_byte >> 6) & 1
	if before_cb != 0 and cb != ((contact_byte >> 6) & 1):
		return c5, cb, "stale_03cb"
	return c5, cb, "refreshed"


def simulate(version: str) -> list[list[str]]:
	rows: list[list[str]] = []
	c5 = 0
	cb = 0
	for index, (kind, contact_byte) in enumerate(HITS):
		before_c5 = c5
		before_cb = cb
		c5, cb, event = apply_contact(version, c5, cb, contact_byte)
		rows.append([
			version,
			str(index),
			kind,
			f"{contact_byte:02X}",
			f"{before_c5:02X}",
			f"{before_cb:02X}",
			f"{c5:02X}",
			f"{cb:02X}",
			event,
		])
	return rows


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"step",
		"hit_kind",
		"contact_byte",
		"before_03c5",
		"before_03cb",
		"after_03c5",
		"after_03cb",
		"event",
	])
	for version in ["v50_stale_03cb", "v51_refresh_03cb"]:
		writer.writerows(simulate(version))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
