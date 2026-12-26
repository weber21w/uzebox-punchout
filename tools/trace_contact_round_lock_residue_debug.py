#!/usr/bin/env python3
"""Trace v73 preservation of completed-contact debug during residue cleanup.

v71/v72 split completed $B457 residue from true pending cancellation, but the
shared cleanup helper still erased last_contact_byte/last_hit_kind for residue-
only cleanup. v73 preserves those completed-contact diagnostics when only RAM
residue is being cleared, while true queued/in-flight cancellation still clears
them.
"""

import csv
import sys

IDLE = 0x00
PENDING_CLEAR = 0x0A
RESIDUE_CLEAR = 0x0F


ACTIVE_FIELDS = ("last_reason", "last_contact_byte", "last_hit_kind", "last_control_reason")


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


def clear_common(ram: dict[str, int]) -> None:
	for k in ("pending", "queued_contact_byte", "CF", "D5", "D7", "C1", "03C1", "03C3", "03C4", "05D2"):
		ram[k] = 0
	ram["queued_hit_kind"] = 0xFF
	ram["queued_control_reason"] = 0


def clear_v72(ram: dict[str, int]) -> int:
	if not b457_state_is_armed(ram):
		return IDLE
	active = b457_pending_payload_is_armed(ram)
	clear_common(ram)
	ram["last_reason"] = 0
	ram["last_contact_byte"] = 0
	ram["last_hit_kind"] = 0xFF
	ram["last_control_reason"] = 0
	return PENDING_CLEAR if active else RESIDUE_CLEAR


def clear_v73(ram: dict[str, int]) -> int:
	if not b457_state_is_armed(ram):
		return IDLE
	active = b457_pending_payload_is_armed(ram)
	clear_common(ram)
	if active:
		ram["last_reason"] = 0
		ram["last_contact_byte"] = 0
		ram["last_hit_kind"] = 0xFF
		ram["last_control_reason"] = 0
	return PENDING_CLEAR if active else RESIDUE_CLEAR


def fmt_field(ram: dict[str, int], key: str) -> str:
	value = ram.get(key, 0xFF if key.endswith("hit_kind") else 0)
	return f"{value:02X}"


def cases() -> list[tuple[str, dict[str, int]]]:
	completed_debug = {
		"last_reason": 0x02,
		"last_contact_byte": 0x60,
		"last_hit_kind": 0x02,
		"last_control_reason": 0x04,
	}
	return [
		("residue_completed_counter", {**completed_debug, "CF": 1, "C1": 0x99, "03C1": 0x0A}),
		("residue_reload_only", {**completed_debug, "03C4": 1, "05D2": 1}),
		("true_pending_clears_debug", {**completed_debug, "pending": 1, "queued_contact_byte": 0x20, "queued_hit_kind": 0, "queued_control_reason": 1, "CF": 1, "D5": 0x80, "D7": 0x80, "03C3": 1}),
		("idle_preserves_existing_debug", {**completed_debug}),
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"v72_result",
		"v72_last_contact_byte",
		"v72_last_hit_kind",
		"v72_last_control_reason",
		"v73_result",
		"v73_last_contact_byte",
		"v73_last_hit_kind",
		"v73_last_control_reason",
	])
	for name, base in cases():
		ram72 = dict(base)
		ram73 = dict(base)
		r72 = clear_v72(ram72)
		r73 = clear_v73(ram73)
		writer.writerow([
			name,
			f"{r72:02X}",
			fmt_field(ram72, "last_contact_byte"),
			fmt_field(ram72, "last_hit_kind"),
			fmt_field(ram72, "last_control_reason"),
			f"{r73:02X}",
			fmt_field(ram73, "last_contact_byte"),
			fmt_field(ram73, "last_hit_kind"),
			fmt_field(ram73, "last_control_reason"),
		])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
