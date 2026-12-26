#!/usr/bin/env python3
"""Trace v66 $B457 Mac-hit queue busy guard.

v65 allowed a second Mac-hit contact request to overwrite the still-pending
$B457 contact byte before the first request completed. v66 drops the second
request while the countdown/gate state is still active, preserving the original
contact byte and reporting PO_CONTACT_RESULT_B457_BUSY_DROP.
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


def arm(ram: dict[int, int], contact_byte: int) -> None:
	ram[0x00CF] = 0x01
	ram[0x00D5] = 0x80
	ram[0x00D7] = 0x80
	ram[0x00C1] = 0x99
	ram[0x03C1] = 0x00
	ram[0x03C3] = 0x01
	ram[0x03C4] = 0x01
	ram[0x05D2] = 0x01
	ram["contact_byte"] = contact_byte
	ram["pending"] = 1
	ram["result"] = WAIT


def busy_v66(ram: dict[int, int]) -> bool:
	return (
		ram.get("pending", 0) != 0
		or ram.get(0x03C3, 0) != 0
		or (ram.get(0x00D5, 0) & 0x80) != 0
		or (ram.get(0x00D7, 0) & 0x80) != 0
	)


def queue_v65(ram: dict[int, int], contact_byte: int) -> None:
	arm(ram, contact_byte)


def queue_v66(ram: dict[int, int], contact_byte: int) -> None:
	if busy_v66(ram):
		ram["dropped_contact_byte"] = contact_byte
		ram["result"] = BUSY_DROP
		return
	arm(ram, contact_byte)


def freeze_from_byte(value: int) -> int:
	v = (value & 0x30) >> 3
	out = v + (v >> 1)
	return 1 if out == 0 else out


def frame_b457(ram: dict[int, int]) -> None:
	if ram.get(0x00CF, 0) == 0 or ram.get(0x03C3, 0) == 0:
		ram["result"] = 0
		return
	if ram.get(0x00D5, 0) & 0x80:
		ram[0x00D5] &= 0x7F
	if ram.get(0x00D7, 0) & 0x80:
		ram[0x00D7] &= 0x7F
	ram[0x03C3] = (ram.get(0x03C3, 0) - 1) & 0xFF
	if ram[0x03C3] == 0:
		contact_byte = ram.get("contact_byte", 0)
		ram[0x0322] = freeze_from_byte(contact_byte)
		ram[0x0321] = 0
		ram[0x03C5] = (contact_byte >> 5) & 1
		ram[0x03CB] = (contact_byte >> 6) & 1
		ram[0x0036] = 0x02
		ram[0x0070] = 0x48
		ram[0x0061] = 0x48
		ram[0x0060] = 0x81
		ram["pending"] = 0
		ram["result"] = WRITE36


def run_case(first: str, second: str) -> tuple[dict[int, int], dict[int, int]]:
	v65: dict[int, int] = {}
	v66: dict[int, int] = {}
	arm(v65, CONTACT[first])
	arm(v66, CONTACT[first])
	queue_v65(v65, CONTACT[second])
	queue_v66(v66, CONTACT[second])
	frame_b457(v65)
	frame_b457(v66)
	return v65, v66


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"v65_completed_contact",
		"v65_result",
		"v65_0322",
		"v65_03c5",
		"v65_03cb",
		"v66_completed_contact",
		"v66_queue_result",
		"v66_completed_result",
		"v66_0322",
		"v66_03c5",
		"v66_03cb",
		"v66_dropped_contact",
	])
	for first, second in [("head", "counter"), ("body", "star"), ("star", "head")]:
		v65, v66 = run_case(first, second)
		writer.writerow([
			f"{first}_then_{second}",
			f"{v65.get('contact_byte', 0):02X}",
			f"{v65.get('result', 0):02X}",
			f"{v65.get(0x0322, 0):02X}",
			f"{v65.get(0x03C5, 0):02X}",
			f"{v65.get(0x03CB, 0):02X}",
			f"{v66.get('contact_byte', 0):02X}",
			f"{BUSY_DROP:02X}",
			f"{v66.get('result', 0):02X}",
			f"{v66.get(0x0322, 0):02X}",
			f"{v66.get(0x03C5, 0):02X}",
			f"{v66.get(0x03CB, 0):02X}",
			f"{v66.get('dropped_contact_byte', 0):02X}",
		])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
