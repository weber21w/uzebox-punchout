#!/usr/bin/env python3
"""Trace v67 split between pending $B457 payload and busy-drop debug state.

v66 added a queue busy guard, but its busy-drop path still wrote the shared
last_contact_byte field. The translated $B457 completion path also decoded from
that same field, so a dropped second hit could still change the first in-flight
hit's freeze/flag byte. v67 decodes from queued_contact_byte instead.
"""

import csv
import sys

CONTACT = {
	"body": 0x20,
	"head": 0x10,
	"counter": 0x60,
	"star": 0x30,
}
WAIT = 1
BUSY_DROP = 14
WRITE36 = 2


def freeze_from_byte(value: int) -> int:
	v = (value & 0x30) >> 3
	out = v + (v >> 1)
	return 1 if out == 0 else out


def arm_v66(ram: dict[int | str, int], contact_byte: int) -> None:
	ram[0x00CF] = 0x01
	ram[0x00D5] = 0x80
	ram[0x00D7] = 0x80
	ram[0x03C3] = 0x01
	ram["pending"] = 1
	ram["last_contact_byte"] = contact_byte
	ram["last_result"] = WAIT


def arm_v67(ram: dict[int | str, int], contact_byte: int) -> None:
	arm_v66(ram, contact_byte)
	ram["queued_contact_byte"] = contact_byte


def busy(ram: dict[int | str, int]) -> bool:
	return (
		ram.get("pending", 0) != 0
		or ram.get(0x03C3, 0) != 0
		or (ram.get(0x00D5, 0) & 0x80) != 0
		or (ram.get(0x00D7, 0) & 0x80) != 0
	)


def queue_busy_v66(ram: dict[int | str, int], contact_byte: int) -> None:
	if busy(ram):
		ram["last_contact_byte"] = contact_byte
		ram["dropped_contact_byte"] = contact_byte
		ram["last_result"] = BUSY_DROP
		return
	arm_v66(ram, contact_byte)


def queue_busy_v67(ram: dict[int | str, int], contact_byte: int) -> None:
	if busy(ram):
		ram["last_contact_byte"] = contact_byte
		ram["dropped_contact_byte"] = contact_byte
		ram["last_result"] = BUSY_DROP
		return
	arm_v67(ram, contact_byte)


def frame_b457_v66(ram: dict[int | str, int]) -> None:
	contact_byte = ram.get("last_contact_byte", 0)
	ram[0x0322] = freeze_from_byte(contact_byte)
	ram[0x03C5] = (contact_byte >> 5) & 1
	ram[0x03CB] = (contact_byte >> 6) & 1
	ram[0x0036] = 0x02
	ram["completed_contact_byte"] = contact_byte
	ram["pending"] = 0
	ram["last_result"] = WRITE36


def frame_b457_v67(ram: dict[int | str, int]) -> None:
	contact_byte = ram.get("queued_contact_byte", 0)
	ram[0x0322] = freeze_from_byte(contact_byte)
	ram[0x03C5] = (contact_byte >> 5) & 1
	ram[0x03CB] = (contact_byte >> 6) & 1
	ram[0x0036] = 0x02
	ram["completed_contact_byte"] = contact_byte
	ram["last_contact_byte"] = contact_byte
	ram["queued_contact_byte"] = 0
	ram["pending"] = 0
	ram["last_result"] = WRITE36


def run_case(first: str, second: str) -> tuple[dict[int | str, int], dict[int | str, int]]:
	v66: dict[int | str, int] = {}
	v67: dict[int | str, int] = {}
	arm_v66(v66, CONTACT[first])
	arm_v67(v67, CONTACT[first])
	queue_busy_v66(v66, CONTACT[second])
	queue_busy_v67(v67, CONTACT[second])
	frame_b457_v66(v66)
	frame_b457_v67(v67)
	return v66, v67


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"expected_first_contact",
		"dropped_second_contact",
		"v66_completed_contact",
		"v66_0322",
		"v66_03c5",
		"v66_03cb",
		"v67_completed_contact",
		"v67_0322",
		"v67_03c5",
		"v67_03cb",
		"v67_queue_result",
	])
	for first, second in [("head", "counter"), ("body", "star"), ("star", "head")]:
		v66, v67 = run_case(first, second)
		writer.writerow([
			f"{first}_then_{second}",
			f"{CONTACT[first]:02X}",
			f"{CONTACT[second]:02X}",
			f"{v66.get('completed_contact_byte', 0):02X}",
			f"{v66.get(0x0322, 0):02X}",
			f"{v66.get(0x03C5, 0):02X}",
			f"{v66.get(0x03CB, 0):02X}",
			f"{v67.get('completed_contact_byte', 0):02X}",
			f"{v67.get(0x0322, 0):02X}",
			f"{v67.get(0x03C5, 0):02X}",
			f"{v67.get(0x03CB, 0):02X}",
			f"{BUSY_DROP:02X}",
		])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
