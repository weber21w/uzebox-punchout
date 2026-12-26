#!/usr/bin/env python3
"""Trace v77 guard for unsupported opponent contact-control reasons.

Before v77, PO_ContactVM_QueueOpponentInteraction() treated malformed opponent
control reasons as a generic BLOCKED result. It did not distinguish a caller
error from a normal gameplay block, and it did not record the rejected control
reason in the existing per-frame drop sidecar.

v77 gives this path its own BAD_OPPONENT_CONTROL_DROP result and records the
bad control reason without writing $36/$39/$90 or mutating an active bridge.
"""

import csv
import sys

WRITE36_BRIDGE = 0x05
BLOCKED = 0x04
BAD_OPPONENT_CONTROL_DROP = 0x13

OPPONENT_WHIFF = 0x06
OPPONENT_HIT = 0x07

FLAGS_FOR_CONTROL = {
	OPPONENT_WHIFF: 0x08,
	OPPONENT_HIT: 0x02,
}


def queue_v76(ram: dict[str, int], control_reason: int) -> int:
	flags36 = FLAGS_FOR_CONTROL.get(control_reason, 0x00)
	if flags36 == 0:
		return BLOCKED
	ram["36"] = flags36
	ram["37"] = 0x00
	ram["39"] = 0x01
	ram["90"] = 0x01
	ram["selector_bridge_owned"] = 1
	ram["selector_bridge_flags36"] = flags36
	return WRITE36_BRIDGE


def queue_v77(ram: dict[str, int], control_reason: int) -> int:
	flags36 = FLAGS_FOR_CONTROL.get(control_reason, 0x00)
	if flags36 == 0:
		ram["last_drop_control_reason"] = control_reason
		ram["last_drop_hit_kind"] = 0xFF
		ram["last_drop_contact_byte"] = 0x00
		return BAD_OPPONENT_CONTROL_DROP
	ram["36"] = flags36
	ram["37"] = 0x00
	ram["39"] = 0x01
	ram["90"] = 0x01
	ram["selector_bridge_owned"] = 1
	ram["selector_bridge_flags36"] = flags36
	return WRITE36_BRIDGE


def fmt(ram: dict[str, int], key: str, default: int = 0) -> str:
	return f"{ram.get(key, default):02X}"


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"control_reason",
		"v76_result",
		"v76_36",
		"v76_39",
		"v76_90",
		"v76_bridge_owned",
		"v77_result",
		"v77_36",
		"v77_39",
		"v77_90",
		"v77_bridge_owned",
		"v77_drop_control",
		"v77_drop_hit_kind",
		"v77_drop_contact",
	])
	for name, control_reason in [
		("valid_whiff", OPPONENT_WHIFF),
		("valid_hit", OPPONENT_HIT),
		("bad_none", 0x00),
		("bad_ff", 0xFF),
	]:
		ram76: dict[str, int] = {}
		ram77: dict[str, int] = {}
		r76 = queue_v76(ram76, control_reason)
		r77 = queue_v77(ram77, control_reason)
		writer.writerow([
			name,
			f"{control_reason:02X}",
			f"{r76:02X}",
			fmt(ram76, "36"),
			fmt(ram76, "39"),
			fmt(ram76, "90"),
			fmt(ram76, "selector_bridge_owned"),
			f"{r77:02X}",
			fmt(ram77, "36"),
			fmt(ram77, "39"),
			fmt(ram77, "90"),
			fmt(ram77, "selector_bridge_owned"),
			fmt(ram77, "last_drop_control_reason"),
			fmt(ram77, "last_drop_hit_kind", 0xFF),
			fmt(ram77, "last_drop_contact_byte"),
		])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
