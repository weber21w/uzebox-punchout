#!/usr/bin/env python3
"""Trace v81 Mac-hit queue behavior while an opponent selector bridge exists.

v80 always dropped selector_bridge_owned when a Mac-hit $B457 request queued.
If the opponent bridge was still pending in $36, that lost the bridge owner
sidecar before the v79 completion hold could let $B10A/$B139 consume it.
v81 preserves live bridge ownership and only drops stale ownership.
"""

import csv
import sys

WAIT = 0x01
OPPONENT_WHIFF = 0x06
OPPONENT_HIT = 0x07
MAC_BODY_HIT = 0x00


def bridge_pending(ram: dict[str, int]) -> bool:
	return (
		ram.get("selector_bridge_owned", 0) != 0
		and (ram.get("36", 0) & 0x80) == 0
		and ram.get("36", 0) == ram.get("selector_bridge_flags36", 0)
	)


def write_bridge(ram: dict[str, int], flags36: int) -> None:
	ram["36"] = flags36
	ram["37"] = 0x00
	ram["39"] = 0x01
	ram["90"] = 0x01
	ram["selector_bridge_owned"] = 1
	ram["selector_bridge_flags36"] = flags36


def drop_ownership(ram: dict[str, int]) -> None:
	ram["selector_bridge_owned"] = 0
	ram["selector_bridge_flags36"] = 0


def arm_b457(ram: dict[str, int]) -> None:
	ram["CF"] = 0x01
	ram["D5"] = 0x80
	ram["D7"] = 0x80
	ram["03C3"] = 0x01
	ram["queued_contact_byte"] = 0x20
	ram["queued_hit_kind"] = MAC_BODY_HIT
	ram["pending"] = 1


def queue_mac_hit_v80(ram: dict[str, int]) -> int:
	arm_b457(ram)
	drop_ownership(ram)
	return WAIT


def queue_mac_hit_v81(ram: dict[str, int]) -> int:
	arm_b457(ram)
	if ram.get("selector_bridge_owned", 0) != 0 and not bridge_pending(ram):
		drop_ownership(ram)
	return WAIT


def fmt(ram: dict[str, int], key: str, default: int = 0) -> str:
	return f"{ram.get(key, default):02X}"


def setup(state: str) -> dict[str, int]:
	ram: dict[str, int] = {}
	if state == "pending_whiff":
		write_bridge(ram, 0x08)
	elif state == "pending_hit":
		write_bridge(ram, 0x02)
	elif state == "locked_old_bridge":
		write_bridge(ram, 0x02)
		ram["36"] = 0x80
	elif state == "replaced_old_bridge":
		write_bridge(ram, 0x02)
		ram["36"] = 0x04
	elif state == "no_bridge":
		pass
	else:
		raise ValueError(state)
	return ram


def run_case(name: str, state: str) -> list[str]:
	ram80 = setup(state)
	ram81 = setup(state)
	r80 = queue_mac_hit_v80(ram80)
	r81 = queue_mac_hit_v81(ram81)
	return [
		name,
		state,
		f"{r80:02X}", fmt(ram80, "36"), fmt(ram80, "39"), fmt(ram80, "90"),
		fmt(ram80, "selector_bridge_owned"), fmt(ram80, "selector_bridge_flags36"),
		f"{r81:02X}", fmt(ram81, "36"), fmt(ram81, "39"), fmt(ram81, "90"),
		fmt(ram81, "selector_bridge_owned"), fmt(ram81, "selector_bridge_flags36"),
		"preserved_live_bridge_owner" if ram81.get("selector_bridge_owned", 0) else "ownership_clear_or_absent",
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"bridge_state_before_mac_hit",
		"v80_result",
		"v80_36",
		"v80_39",
		"v80_90",
		"v80_bridge_owned",
		"v80_bridge_flags36",
		"v81_result",
		"v81_36",
		"v81_39",
		"v81_90",
		"v81_bridge_owned",
		"v81_bridge_flags36",
		"v81_note",
	])
	for row in [
		run_case("mac_hit_while_whiff_bridge_pending", "pending_whiff"),
		run_case("mac_hit_while_hit_bridge_pending", "pending_hit"),
		run_case("mac_hit_after_old_bridge_locked", "locked_old_bridge"),
		run_case("mac_hit_after_old_bridge_replaced", "replaced_old_bridge"),
		run_case("mac_hit_without_bridge", "no_bridge"),
	]:
		writer.writerow(row)
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
