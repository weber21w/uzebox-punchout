#!/usr/bin/env python3
"""Trace v78 busy guard for the opponent selector bridge.

v77 validated malformed opponent control reasons, but a second valid opponent
whiff/hit bridge request could still overwrite a still-pending contact-owned
$36/$39/$90 bridge before $B10A/$B139 consumed it.

v78 treats the pending contact-owned opponent bridge like the $B457 Mac-hit
single-entry queue: a second valid opponent bridge request is dropped into a
sidecar result without mutating the active selector bytes.
"""

import csv
import sys

WRITE36_BRIDGE = 0x05
OPPONENT_BRIDGE_BUSY_DROP = 0x14

OPPONENT_WHIFF = 0x06
OPPONENT_HIT = 0x07

CONTACT_REASON = {
	OPPONENT_WHIFF: 0x06,
	OPPONENT_HIT: 0x07,
}

FLAGS_FOR_CONTROL = {
	OPPONENT_WHIFF: 0x08,
	OPPONENT_HIT: 0x02,
}


def write_bridge(ram: dict[str, int], flags36: int) -> None:
	ram["36"] = flags36
	ram["37"] = 0x00
	ram["39"] = 0x01
	ram["90"] = 0x01
	ram["selector_bridge_owned"] = 1
	ram["selector_bridge_flags36"] = flags36


def queue_v77(ram: dict[str, int], control_reason: int) -> int:
	flags36 = FLAGS_FOR_CONTROL[control_reason]
	write_bridge(ram, flags36)
	return WRITE36_BRIDGE


def bridge_pending(ram: dict[str, int]) -> bool:
	return (
		ram.get("selector_bridge_owned", 0) != 0
		and (ram.get("36", 0) & 0x80) == 0
		and ram.get("36", 0) == ram.get("selector_bridge_flags36", 0)
	)


def drop_ownership(ram: dict[str, int]) -> None:
	ram["selector_bridge_owned"] = 0
	ram["selector_bridge_flags36"] = 0


def queue_v78(ram: dict[str, int], control_reason: int) -> int:
	flags36 = FLAGS_FOR_CONTROL[control_reason]
	if bridge_pending(ram):
		ram["last_drop_reason"] = CONTACT_REASON[control_reason]
		ram["last_drop_control_reason"] = control_reason
		ram["last_drop_hit_kind"] = 0xFF
		ram["last_drop_contact_byte"] = 0x00
		return OPPONENT_BRIDGE_BUSY_DROP
	if ram.get("selector_bridge_owned", 0) != 0:
		drop_ownership(ram)
	write_bridge(ram, flags36)
	return WRITE36_BRIDGE


def fmt(ram: dict[str, int], key: str, default: int = 0) -> str:
	return f"{ram.get(key, default):02X}"


def run_case(name: str, first: int, second: int, preconsume: str = "") -> list[str]:
	ram77: dict[str, int] = {}
	ram78: dict[str, int] = {}
	queue_v77(ram77, first)
	queue_v78(ram78, first)
	if preconsume == "locked":
		ram77["36"] = 0x80
		ram78["36"] = 0x80
	elif preconsume == "replaced":
		ram77["36"] = 0x04
		ram78["36"] = 0x04
	r77 = queue_v77(ram77, second)
	r78 = queue_v78(ram78, second)
	return [
		name,
		f"{first:02X}",
		f"{second:02X}",
		preconsume or "pending",
		f"{r77:02X}",
		fmt(ram77, "36"),
		fmt(ram77, "39"),
		fmt(ram77, "90"),
		fmt(ram77, "selector_bridge_owned"),
		fmt(ram77, "selector_bridge_flags36"),
		f"{r78:02X}",
		fmt(ram78, "36"),
		fmt(ram78, "39"),
		fmt(ram78, "90"),
		fmt(ram78, "selector_bridge_owned"),
		fmt(ram78, "selector_bridge_flags36"),
		fmt(ram78, "last_drop_reason"),
		fmt(ram78, "last_drop_control_reason"),
		fmt(ram78, "last_drop_hit_kind", 0xFF),
		fmt(ram78, "last_drop_contact_byte"),
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"first_control",
		"second_control",
		"bridge_state_before_second",
		"v77_second_result",
		"v77_36",
		"v77_39",
		"v77_90",
		"v77_bridge_owned",
		"v77_bridge_flags36",
		"v78_second_result",
		"v78_36",
		"v78_39",
		"v78_90",
		"v78_bridge_owned",
		"v78_bridge_flags36",
		"v78_drop_reason",
		"v78_drop_control",
		"v78_drop_hit_kind",
		"v78_drop_contact",
	])
	for row in [
		run_case("pending_whiff_then_hit", OPPONENT_WHIFF, OPPONENT_HIT),
		run_case("pending_hit_then_whiff", OPPONENT_HIT, OPPONENT_WHIFF),
		run_case("locked_old_bridge_allows_new_hit", OPPONENT_WHIFF, OPPONENT_HIT, "locked"),
		run_case("replaced_old_bridge_allows_new_whiff", OPPONENT_HIT, OPPONENT_WHIFF, "replaced"),
	]:
		writer.writerow(row)
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
