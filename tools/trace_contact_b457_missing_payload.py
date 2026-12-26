#!/usr/bin/env python3
"""Trace v74 guard for armed $B457 state with no queued contact payload.

v73 decodes queued_contact_byte directly at $B457 completion. If the RAM gate
state is armed but the queued payload has already been cleared or was never
seeded, the zero payload decodes into a bogus 1-frame hit-stop and $36=$02.
v74 treats that state as malformed and clears the $B457 arm bytes instead.
"""

import csv
import sys

WAIT = 0x01
WRITE36 = 0x02
MISSING_PAYLOAD_CLEAR = 0x10


def freeze_from_byte(value: int) -> int:
	v = (value & 0x30) >> 3
	out = v + (v >> 1)
	return 1 if out == 0 else out


def clear_b457(ram: dict[str, int]) -> None:
	for key in ("pending", "queued_contact_byte", "CF", "D5", "D7", "C1", "03C1", "03C3", "03C4", "05D2"):
		ram[key] = 0
	ram["queued_hit_kind"] = 0xFF
	ram["queued_control_reason"] = 0


def frame_b457_v73(ram: dict[str, int]) -> int:
	if ram.get("CF", 0) == 0:
		return 0
	c3 = ram.get("03C3", 0)
	if c3 == 0:
		return 0
	if ram.get("D5", 0) & 0x80:
		ram["D5"] &= 0x7F
		ram["D7"] &= 0x7F
		c3 -= 1
		ram["03C3"] = c3
		if c3 != 0:
			return WAIT
	contact_byte = ram.get("queued_contact_byte", 0)
	ram["0322"] = freeze_from_byte(contact_byte)
	ram["03C5"] = (contact_byte >> 5) & 1
	ram["03CB"] = (contact_byte >> 6) & 1
	ram["36"] = 0x02
	ram["completed_contact_byte"] = contact_byte
	return WRITE36


def frame_b457_v74(ram: dict[str, int]) -> int:
	if ram.get("CF", 0) == 0:
		return 0
	c3 = ram.get("03C3", 0)
	if c3 == 0:
		return 0
	if ram.get("D5", 0) & 0x80:
		ram["D5"] &= 0x7F
		ram["D7"] &= 0x7F
		c3 -= 1
		ram["03C3"] = c3
		if c3 != 0:
			return WAIT
	if ram.get("queued_contact_byte", 0) == 0:
		clear_b457(ram)
		ram["last_contact_byte"] = 0
		ram["last_hit_kind"] = 0xFF
		ram["last_control_reason"] = 0
		return MISSING_PAYLOAD_CLEAR
	contact_byte = ram["queued_contact_byte"]
	ram["0322"] = freeze_from_byte(contact_byte)
	ram["03C5"] = (contact_byte >> 5) & 1
	ram["03CB"] = (contact_byte >> 6) & 1
	ram["36"] = 0x02
	ram["completed_contact_byte"] = contact_byte
	return WRITE36


def cases() -> list[tuple[str, dict[str, int]]]:
	return [
		("armed_no_payload", {"CF": 1, "D5": 0x80, "D7": 0x80, "03C3": 1, "queued_contact_byte": 0}),
		("armed_no_payload_with_old_debug", {"CF": 1, "D5": 0x80, "D7": 0x80, "03C3": 1, "queued_contact_byte": 0, "last_contact_byte": 0x60, "last_hit_kind": 2, "last_control_reason": 4}),
		("valid_body_payload", {"CF": 1, "D5": 0x80, "D7": 0x80, "03C3": 1, "queued_contact_byte": 0x20, "queued_hit_kind": 0, "queued_control_reason": 1}),
	]


def fmt(ram: dict[str, int], key: str, default: int = 0) -> str:
	return f"{ram.get(key, default):02X}"


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"v73_result",
		"v73_completed_contact",
		"v73_0322",
		"v73_36",
		"v73_cf",
		"v73_03c3",
		"v74_result",
		"v74_completed_contact",
		"v74_0322",
		"v74_36",
		"v74_cf",
		"v74_03c3",
	])
	for name, base in cases():
		ram73 = dict(base)
		ram74 = dict(base)
		r73 = frame_b457_v73(ram73)
		r74 = frame_b457_v74(ram74)
		writer.writerow([
			name,
			f"{r73:02X}",
			fmt(ram73, "completed_contact_byte"),
			fmt(ram73, "0322"),
			fmt(ram73, "36"),
			fmt(ram73, "CF"),
			fmt(ram73, "03C3"),
			f"{r74:02X}",
			fmt(ram74, "completed_contact_byte"),
			fmt(ram74, "0322"),
			fmt(ram74, "36"),
			fmt(ram74, "CF"),
			fmt(ram74, "03C3"),
		])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
