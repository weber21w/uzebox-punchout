#!/usr/bin/env python3
"""Trace v75 guard for nonzero but unsupported queued $B457 contact bytes.

v74 only guarded the missing-payload case (`queued_contact_byte == $00`). A
malformed nonzero queued payload such as $01 or $FF could still complete through
$B4A2-$B4D1 and produce hit-stop, flags, $36=$02, and FX state even though it
was not one of the currently translated Mac-hit contact bytes. v75 clears that
malformed arm state instead of manufacturing a fake hit.
"""

import csv
import sys

WRITE36 = 0x02
MISSING_PAYLOAD_CLEAR = 0x10
BAD_PAYLOAD_CLEAR = 0x11

KNOWN_CONTACT_BYTES = {0x10, 0x20, 0x30, 0x60}


def freeze_from_byte(value: int) -> int:
	v = (value & 0x30) >> 3
	out = v + (v >> 1)
	return 1 if out == 0 else out


def clear_b457(ram: dict[str, int]) -> None:
	for key in ("pending", "queued_contact_byte", "CF", "D5", "D7", "C1", "03C1", "03C3", "03C4", "05D2"):
		ram[key] = 0
	ram["queued_hit_kind"] = 0xFF
	ram["queued_control_reason"] = 0
	ram["last_contact_byte"] = 0
	ram["last_hit_kind"] = 0xFF
	ram["last_control_reason"] = 0


def complete_v74(ram: dict[str, int]) -> int:
	contact_byte = ram.get("queued_contact_byte", 0)
	if contact_byte == 0:
		clear_b457(ram)
		return MISSING_PAYLOAD_CLEAR
	ram["0322"] = freeze_from_byte(contact_byte)
	ram["03C5"] = (contact_byte >> 5) & 1
	ram["03CB"] = (contact_byte >> 6) & 1
	ram["36"] = 0x02
	ram["60"] = 0x81
	ram["61"] = 0x48
	ram["70"] = 0x48
	ram["completed_contact_byte"] = contact_byte
	ram["pending"] = 0
	ram["queued_contact_byte"] = 0
	return WRITE36


def complete_v75(ram: dict[str, int]) -> int:
	contact_byte = ram.get("queued_contact_byte", 0)
	if contact_byte == 0:
		clear_b457(ram)
		return MISSING_PAYLOAD_CLEAR
	if contact_byte not in KNOWN_CONTACT_BYTES:
		clear_b457(ram)
		return BAD_PAYLOAD_CLEAR
	ram["0322"] = freeze_from_byte(contact_byte)
	ram["03C5"] = (contact_byte >> 5) & 1
	ram["03CB"] = (contact_byte >> 6) & 1
	ram["36"] = 0x02
	ram["60"] = 0x81
	ram["61"] = 0x48
	ram["70"] = 0x48
	ram["completed_contact_byte"] = contact_byte
	ram["pending"] = 0
	ram["queued_contact_byte"] = 0
	return WRITE36


def cases() -> list[tuple[str, int]]:
	return [
		("missing_zero", 0x00),
		("bad_low_bit", 0x01),
		("bad_all_bits", 0xFF),
		("valid_head", 0x10),
		("valid_body", 0x20),
		("valid_star", 0x30),
		("valid_counter", 0x60),
	]


def fmt(ram: dict[str, int], key: str, default: int = 0) -> str:
	return f"{ram.get(key, default):02X}"


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"queued_contact_byte",
		"v74_result",
		"v74_completed_contact",
		"v74_0322",
		"v74_36",
		"v74_60",
		"v75_result",
		"v75_completed_contact",
		"v75_0322",
		"v75_36",
		"v75_60",
		"v75_cf",
		"v75_03c3",
	])
	for name, contact_byte in cases():
		base = {"CF": 1, "D5": 0x80, "D7": 0x80, "03C3": 1, "pending": 1, "queued_contact_byte": contact_byte}
		ram74 = dict(base)
		ram75 = dict(base)
		r74 = complete_v74(ram74)
		r75 = complete_v75(ram75)
		writer.writerow([
			name,
			f"{contact_byte:02X}",
			f"{r74:02X}",
			fmt(ram74, "completed_contact_byte"),
			fmt(ram74, "0322"),
			fmt(ram74, "36"),
			fmt(ram74, "60"),
			f"{r75:02X}",
			fmt(ram75, "completed_contact_byte"),
			fmt(ram75, "0322"),
			fmt(ram75, "36"),
			fmt(ram75, "60"),
			fmt(ram75, "CF"),
			fmt(ram75, "03C3"),
		])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
