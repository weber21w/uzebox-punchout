#!/usr/bin/env python3
"""Trace v68 split between active $B457 debug fields and busy-drop sidecar.

v67 split the queued payload used for completion, but the busy-drop path still
stored the dropped request in the normal last_contact_byte/last_hit_kind fields.
v68 keeps those normal fields tied to the active queued/completed contact and
stores the dropped request in last_drop_* sidecar fields.
"""

import csv
import sys

CONTACT = {
	"head": 0x10,
	"body": 0x20,
	"star": 0x30,
	"counter": 0x60,
}
HIT_KIND = {
	"body": 0,
	"head": 1,
	"counter": 2,
	"star": 3,
}
WAIT = 1
BUSY_DROP = 14


def arm_v67(ram: dict[int | str, int], name: str) -> None:
	ram["pending"] = 1
	ram[0x03C3] = 0x01
	ram[0x00D5] = 0x80
	ram[0x00D7] = 0x80
	ram["queued_contact_byte"] = CONTACT[name]
	ram["queued_hit_kind"] = HIT_KIND[name]
	ram["last_contact_byte"] = CONTACT[name]
	ram["last_hit_kind"] = HIT_KIND[name]
	ram["last_result"] = WAIT


def busy(ram: dict[int | str, int]) -> bool:
	return (
		ram.get("pending", 0) != 0
		or ram.get(0x03C3, 0) != 0
		or (ram.get(0x00D5, 0) & 0x80) != 0
		or (ram.get(0x00D7, 0) & 0x80) != 0
	)


def queue_v67(ram: dict[int | str, int], name: str) -> None:
	if busy(ram):
		ram["last_contact_byte"] = CONTACT[name]
		ram["last_hit_kind"] = HIT_KIND[name]
		ram["last_result"] = BUSY_DROP
		return
	arm_v67(ram, name)


def queue_v68(ram: dict[int | str, int], name: str) -> None:
	if busy(ram):
		ram["last_drop_contact_byte"] = CONTACT[name]
		ram["last_drop_hit_kind"] = HIT_KIND[name]
		ram["last_result"] = BUSY_DROP
		return
	arm_v67(ram, name)


def run_case(first: str, second: str) -> tuple[dict[int | str, int], dict[int | str, int]]:
	v67: dict[int | str, int] = {}
	v68: dict[int | str, int] = {}
	arm_v67(v67, first)
	arm_v67(v68, first)
	queue_v67(v67, second)
	queue_v68(v68, second)
	return v67, v68


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"active_contact",
		"dropped_contact",
		"v67_last_contact_byte",
		"v67_last_hit_kind",
		"v67_drop_sidecar",
		"v68_last_contact_byte",
		"v68_last_hit_kind",
		"v68_drop_contact_byte",
		"v68_drop_hit_kind",
		"v68_result",
	])
	for first, second in [("head", "counter"), ("body", "star"), ("star", "head")]:
		v67, v68 = run_case(first, second)
		writer.writerow([
			f"{first}_then_{second}",
			f"{CONTACT[first]:02X}",
			f"{CONTACT[second]:02X}",
			f"{v67.get('last_contact_byte', 0):02X}",
			f"{v67.get('last_hit_kind', 0xFF):02X}",
			"none",
			f"{v68.get('last_contact_byte', 0):02X}",
			f"{v68.get('last_hit_kind', 0xFF):02X}",
			f"{v68.get('last_drop_contact_byte', 0):02X}",
			f"{v68.get('last_drop_hit_kind', 0xFF):02X}",
			f"{v68.get('last_result', 0):02X}",
		])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
