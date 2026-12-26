#!/usr/bin/env python3
"""Trace v71 split between active $B457 pending cleanup and completed residue cleanup.

v70's aggregate round-lock cleanup marked every $B457 clear as the pending bit.
That was too broad for completed-contact residue such as $CF/$C1/$03C1 after the
contact byte had already decoded. v71 keeps true queued/in-flight cleanup as
bit 01/result 0A and reports residue-only cleanup as bit 10/result 0F.
"""

import csv
import sys

IDLE = 0x00
PENDING_CLEAR = 0x0A
RESIDUE_CLEAR = 0x0F

MASK_PENDING = 0x01
MASK_RESIDUE = 0x10


def b457_state_is_armed(ram: dict[str, int]) -> bool:
	return any(ram.get(k, 0) != 0 for k in ("pending", "CF", "D5", "D7", "C1", "03C1", "03C3", "03C4", "05D2"))


def b457_pending_payload_is_armed(ram: dict[str, int]) -> bool:
	if ram.get("pending", 0) != 0:
		return True
	if ram.get("queued_contact_byte", 0) != 0:
		return True
	if ram.get("queued_hit_kind", 0xFF) != 0xFF:
		return True
	if ram.get("queued_control_reason", 0) != 0:
		return True
	if ram.get("03C3", 0) != 0:
		return True
	if (ram.get("D5", 0) & 0x80) != 0:
		return True
	if (ram.get("D7", 0) & 0x80) != 0:
		return True
	return False


def clear_v70(ram: dict[str, int]) -> tuple[int, int]:
	if not b457_state_is_armed(ram):
		return IDLE, 0
	return PENDING_CLEAR, MASK_PENDING


def clear_v71(ram: dict[str, int]) -> tuple[int, int]:
	if not b457_state_is_armed(ram):
		return IDLE, 0
	if b457_pending_payload_is_armed(ram):
		return PENDING_CLEAR, MASK_PENDING
	return RESIDUE_CLEAR, MASK_RESIDUE


def cases() -> list[tuple[str, dict[str, int]]]:
	return [
		("true_pending_vm", {"pending": 1, "queued_contact_byte": 0x20, "queued_hit_kind": 0, "queued_control_reason": 1, "CF": 1, "03C3": 1, "D5": 0x80, "D7": 0x80}),
		("true_pending_countdown", {"CF": 1, "C1": 0x99, "03C3": 2, "03C4": 1, "05D2": 1}),
		("residue_cf_c1_03c1", {"CF": 1, "C1": 0x99, "03C1": 0x0A}),
		("residue_timer_reload", {"03C4": 1, "05D2": 1}),
		("idle", {}),
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"v70_result",
		"v70_mask",
		"v71_result",
		"v71_mask",
	])
	for name, base in cases():
		r70, m70 = clear_v70(dict(base))
		r71, m71 = clear_v71(dict(base))
		writer.writerow([name, f"{r70:02X}", f"{m70:02X}", f"{r71:02X}", f"{m71:02X}"])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
