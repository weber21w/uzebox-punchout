#!/usr/bin/env python3
"""Trace v82 stale selector-bridge ownership cleanup at $B457 completion.

v81 preserves live opponent selector-bridge ownership when a Mac-hit request
queues behind it.  However, if stale bridge ownership reaches the final $B457
completion write, an old hit-bridge sidecar with flags36=$02 can incorrectly
claim the new Mac-hit $36=$02 request.  v82 drops stale ownership immediately
before the completion write.
"""

import csv
import sys

WRITE36 = 0x02
B457_SELECTOR_BUSY_WAIT = 0x15


def bridge_pending(ram: dict[str, int]) -> bool:
	return (
		ram.get("selector_bridge_owned", 0) != 0
		and (ram.get("36", 0) & 0x80) == 0
		and ram.get("36", 0) == ram.get("selector_bridge_flags36", 0)
	)


def selector_low_pending(ram: dict[str, int]) -> bool:
	flags36 = ram.get("36", 0)
	return (flags36 & 0x80) == 0 and (flags36 & 0x0F) != 0


def drop_ownership(ram: dict[str, int]) -> None:
	ram["selector_bridge_owned"] = 0
	ram["selector_bridge_flags36"] = 0


def setup(state: str) -> dict[str, int]:
	ram = {
		"CF": 0x01,
		"D5": 0x00,
		"D7": 0x00,
		"03C3": 0x01,
		"queued_contact_byte": 0x20,
		"selector_bridge_owned": 0,
		"selector_bridge_flags36": 0,
		"36": 0x00,
		"39": 0x00,
		"90": 0x00,
	}
	if state == "stale_same_flags_idle36":
		ram["selector_bridge_owned"] = 1
		ram["selector_bridge_flags36"] = 0x02
	elif state == "stale_whiff_flags_idle36":
		ram["selector_bridge_owned"] = 1
		ram["selector_bridge_flags36"] = 0x08
	elif state == "stale_same_flags_locked36":
		ram["selector_bridge_owned"] = 1
		ram["selector_bridge_flags36"] = 0x02
		ram["36"] = 0x80
		ram["39"] = 0x01
		ram["90"] = 0x01
	elif state == "live_hit_bridge_pending":
		ram["selector_bridge_owned"] = 1
		ram["selector_bridge_flags36"] = 0x02
		ram["36"] = 0x02
		ram["39"] = 0x01
		ram["90"] = 0x01
	elif state == "no_bridge":
		pass
	else:
		raise ValueError(state)
	return ram


def complete_v81(ram: dict[str, int]) -> int:
	if ram.get("03C3", 0) == 1 and selector_low_pending(ram):
		return B457_SELECTOR_BUSY_WAIT
	ram["36"] = 0x02
	return WRITE36


def complete_v82(ram: dict[str, int]) -> int:
	if ram.get("03C3", 0) == 1 and selector_low_pending(ram):
		return B457_SELECTOR_BUSY_WAIT
	if ram.get("selector_bridge_owned", 0) != 0:
		drop_ownership(ram)
	ram["36"] = 0x02
	return WRITE36


def fmt(ram: dict[str, int], key: str) -> str:
	return f"{ram.get(key, 0):02X}"


def run_case(name: str, state: str) -> list[str]:
	ram81 = setup(state)
	ram82 = setup(state)
	before_pending = bridge_pending(setup(state))
	r81 = complete_v81(ram81)
	r82 = complete_v82(ram82)
	return [
		name,
		state,
		"yes" if before_pending else "no",
		f"{r81:02X}", fmt(ram81, "36"), fmt(ram81, "39"), fmt(ram81, "90"),
		fmt(ram81, "selector_bridge_owned"), fmt(ram81, "selector_bridge_flags36"),
		f"{r82:02X}", fmt(ram82, "36"), fmt(ram82, "39"), fmt(ram82, "90"),
		fmt(ram82, "selector_bridge_owned"), fmt(ram82, "selector_bridge_flags36"),
		"held_live_bridge" if r82 == B457_SELECTOR_BUSY_WAIT else (
			"stale_owner_dropped" if setup(state).get("selector_bridge_owned", 0) != 0 and ram82.get("selector_bridge_owned", 0) == 0 else "owner_clear_or_absent"
		),
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"state_before_completion",
		"bridge_pending_before",
		"v81_result",
		"v81_36",
		"v81_39",
		"v81_90",
		"v81_bridge_owned",
		"v81_bridge_flags36",
		"v82_result",
		"v82_36",
		"v82_39",
		"v82_90",
		"v82_bridge_owned",
		"v82_bridge_flags36",
		"v82_note",
	])
	for name, state in [
		("idle_36_with_old_hit_owner", "stale_same_flags_idle36"),
		("idle_36_with_old_whiff_owner", "stale_whiff_flags_idle36"),
		("locked_36_with_old_hit_owner", "stale_same_flags_locked36"),
		("live_hit_bridge_still_pending", "live_hit_bridge_pending"),
		("plain_mac_hit_completion", "no_bridge"),
	]:
		writer.writerow(run_case(name, state))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
