#!/usr/bin/env python3
"""Trace v76 guard for unsupported Mac-hit kind values.

Before v76, PO_ContactVM_QueueMacHit() accepted any hit_kind value. Unknown
values fell through ContactByteForHitKind() as a body hit ($20), which could
manufacture a valid $B457 body contact from malformed caller state. v76 rejects
unsupported hit-kind values at the queue boundary and leaves the active contact
payload/RAM unchanged.
"""

import csv
import sys

WAIT = 0x01
BAD_HIT_KIND_DROP = 0x12
BUSY_DROP = 0x0E

BODY = 0x00
HEAD = 0x01
COUNTER = 0x02
STAR = 0x03

CONTACT_FOR_KIND = {
	BODY: 0x20,
	HEAD: 0x10,
	COUNTER: 0x60,
	STAR: 0x30,
}


def queue_v75(ram: dict[str, int], hit_kind: int) -> int:
	contact_byte = CONTACT_FOR_KIND.get(hit_kind, 0x20)
	ram["CF"] = 0x01
	ram["D5"] = 0x80
	ram["D7"] = 0x80
	ram["03C3"] = 0x01
	ram["pending"] = 1
	ram["queued_contact_byte"] = contact_byte
	ram["queued_hit_kind"] = hit_kind
	ram["last_contact_byte"] = contact_byte
	ram["last_hit_kind"] = hit_kind
	return WAIT


def busy(ram: dict[str, int]) -> bool:
	return (
		ram.get("pending", 0) != 0
		or ram.get("03C3", 0) != 0
		or (ram.get("D5", 0) & 0x80) != 0
		or (ram.get("D7", 0) & 0x80) != 0
	)


def queue_v76(ram: dict[str, int], hit_kind: int) -> int:
	if hit_kind not in CONTACT_FOR_KIND:
		ram["last_drop_hit_kind"] = hit_kind
		ram["last_drop_contact_byte"] = 0x00
		return BAD_HIT_KIND_DROP
	if busy(ram):
		ram["last_drop_hit_kind"] = hit_kind
		ram["last_drop_contact_byte"] = CONTACT_FOR_KIND[hit_kind]
		return BUSY_DROP
	contact_byte = CONTACT_FOR_KIND[hit_kind]
	ram["CF"] = 0x01
	ram["D5"] = 0x80
	ram["D7"] = 0x80
	ram["03C3"] = 0x01
	ram["pending"] = 1
	ram["queued_contact_byte"] = contact_byte
	ram["queued_hit_kind"] = hit_kind
	ram["last_contact_byte"] = contact_byte
	ram["last_hit_kind"] = hit_kind
	return WAIT


def fmt(ram: dict[str, int], key: str, default: int = 0) -> str:
	return f"{ram.get(key, default):02X}"


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"hit_kind",
		"v75_result",
		"v75_queued_contact",
		"v75_queued_hit_kind",
		"v75_cf",
		"v75_03c3",
		"v76_result",
		"v76_queued_contact",
		"v76_queued_hit_kind",
		"v76_cf",
		"v76_03c3",
		"v76_drop_hit_kind",
		"v76_drop_contact",
	])
	for name, hit_kind in [
		("valid_body", BODY),
		("valid_counter", COUNTER),
		("bad_04", 0x04),
		("bad_ff", 0xFF),
	]:
		ram75: dict[str, int] = {}
		ram76: dict[str, int] = {}
		r75 = queue_v75(ram75, hit_kind)
		r76 = queue_v76(ram76, hit_kind)
		writer.writerow([
			name,
			f"{hit_kind:02X}",
			f"{r75:02X}",
			fmt(ram75, "queued_contact_byte"),
			fmt(ram75, "queued_hit_kind", 0xFF),
			fmt(ram75, "CF"),
			fmt(ram75, "03C3"),
			f"{r76:02X}",
			fmt(ram76, "queued_contact_byte"),
			fmt(ram76, "queued_hit_kind", 0xFF),
			fmt(ram76, "CF"),
			fmt(ram76, "03C3"),
			fmt(ram76, "last_drop_hit_kind", 0xFF),
			fmt(ram76, "last_drop_contact_byte"),
		])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
