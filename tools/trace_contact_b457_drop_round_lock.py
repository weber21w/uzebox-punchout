#!/usr/bin/env python3
"""Trace v69 preservation of $B457 busy-drop sidecar through round-lock cleanup.

v68 split dropped Mac-hit requests into last_drop_* fields, but ClearPending()
still erased that sidecar during same-frame count/get-up cleanup. v69 makes the
drop sidecar per-frame only: BeginFrame() clears it, while round-lock cleanup
clears pending contact state without hiding a refused request that happened in
that frame.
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
PENDING_CLEAR = 10


def arm(ram: dict[int | str, int], name: str) -> None:
	ram["pending"] = 1
	ram[0x00CF] = 0x01
	ram[0x00D5] = 0x80
	ram[0x00D7] = 0x80
	ram[0x00C1] = 0x99
	ram[0x03C3] = 0x01
	ram[0x03C4] = 0x01
	ram[0x05D2] = 0x01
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


def queue_drop(ram: dict[int | str, int], name: str) -> None:
	if busy(ram):
		ram["last_drop_contact_byte"] = CONTACT[name]
		ram["last_drop_hit_kind"] = HIT_KIND[name]
		ram["last_result"] = BUSY_DROP
		return
	arm(ram, name)


def clear_pending_v68(ram: dict[int | str, int]) -> None:
	if not any([
		ram.get("pending", 0), ram.get(0x00CF, 0), ram.get(0x00D5, 0),
		ram.get(0x00D7, 0), ram.get(0x00C1, 0), ram.get(0x03C3, 0),
		ram.get(0x03C4, 0), ram.get(0x05D2, 0),
	]):
		return
	ram["pending"] = 0
	ram["queued_contact_byte"] = 0
	ram["queued_hit_kind"] = 0xFF
	ram["last_contact_byte"] = 0
	ram["last_hit_kind"] = 0xFF
	ram["last_drop_contact_byte"] = 0
	ram["last_drop_hit_kind"] = 0xFF
	for addr in [0x00CF, 0x00D5, 0x00D7, 0x00C1, 0x03C3, 0x03C4, 0x05D2]:
		ram[addr] = 0
	ram["last_result"] = PENDING_CLEAR


def clear_pending_v69(ram: dict[int | str, int]) -> None:
	if not any([
		ram.get("pending", 0), ram.get(0x00CF, 0), ram.get(0x00D5, 0),
		ram.get(0x00D7, 0), ram.get(0x00C1, 0), ram.get(0x03C3, 0),
		ram.get(0x03C4, 0), ram.get(0x05D2, 0),
	]):
		return
	ram["pending"] = 0
	ram["queued_contact_byte"] = 0
	ram["queued_hit_kind"] = 0xFF
	ram["last_contact_byte"] = 0
	ram["last_hit_kind"] = 0xFF
	for addr in [0x00CF, 0x00D5, 0x00D7, 0x00C1, 0x03C3, 0x03C4, 0x05D2]:
		ram[addr] = 0
	ram["last_result"] = PENDING_CLEAR


def begin_frame(ram: dict[int | str, int]) -> None:
	ram["last_drop_contact_byte"] = 0
	ram["last_drop_hit_kind"] = 0xFF


def run_case(first: str, second: str) -> tuple[dict[int | str, int], dict[int | str, int], dict[int | str, int]]:
	v68: dict[int | str, int] = {}
	v69: dict[int | str, int] = {}
	v69_next: dict[int | str, int] = {}
	arm(v68, first)
	arm(v69, first)
	queue_drop(v68, second)
	queue_drop(v69, second)
	clear_pending_v68(v68)
	clear_pending_v69(v69)
	v69_next.update(v69)
	begin_frame(v69_next)
	return v68, v69, v69_next


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"active_contact",
		"dropped_contact",
		"v68_after_round_lock_drop_contact",
		"v68_after_round_lock_drop_hit_kind",
		"v69_after_round_lock_drop_contact",
		"v69_after_round_lock_drop_hit_kind",
		"v69_after_next_begin_frame_drop_contact",
		"v69_after_next_begin_frame_drop_hit_kind",
		"v69_result",
	])
	for first, second in [("head", "counter"), ("body", "star"), ("star", "head")]:
		v68, v69, v69_next = run_case(first, second)
		writer.writerow([
			f"{first}_then_{second}_round_lock",
			f"{CONTACT[first]:02X}",
			f"{CONTACT[second]:02X}",
			f"{v68.get('last_drop_contact_byte', 0):02X}",
			f"{v68.get('last_drop_hit_kind', 0xFF):02X}",
			f"{v69.get('last_drop_contact_byte', 0):02X}",
			f"{v69.get('last_drop_hit_kind', 0xFF):02X}",
			f"{v69_next.get('last_drop_contact_byte', 0):02X}",
			f"{v69_next.get('last_drop_hit_kind', 0xFF):02X}",
			f"{v69.get('last_result', 0):02X}",
		])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
