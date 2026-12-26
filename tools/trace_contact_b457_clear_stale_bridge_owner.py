#!/usr/bin/env python3
"""Trace v83 stale selector-bridge ownership cleanup during $B457 clears.

v82 dropped stale bridge ownership at successful $B457 completion, but isolated
$B457 clear paths could still leave stale selector_bridge_owned/flags36 sidecar
state behind.  v83 centralizes stale-owner dropping for malformed-payload clears
and explicit ClearPending() cancellation while preserving a live opponent bridge.
"""

import csv
import sys

PENDING_CLEAR = 0x0A
BAD_PAYLOAD_CLEAR = 0x11


def bridge_pending(ram: dict[str, int]) -> bool:
	return (
		ram.get("selector_bridge_owned", 0) != 0
		and (ram.get("36", 0) & 0x80) == 0
		and ram.get("36", 0) == ram.get("selector_bridge_flags36", 0)
	)


def drop_stale_owner(ram: dict[str, int]) -> None:
	if ram.get("selector_bridge_owned", 0) and not bridge_pending(ram):
		ram["selector_bridge_owned"] = 0
		ram["selector_bridge_flags36"] = 0


def setup(state: str) -> dict[str, int]:
	ram = {
		"CF": 0x01,
		"D5": 0x80,
		"D7": 0x80,
		"C1": 0x99,
		"03C1": 0x00,
		"03C3": 0x01,
		"03C4": 0x01,
		"05D2": 0x01,
		"queued_contact_byte": 0x20,
		"selector_bridge_owned": 0,
		"selector_bridge_flags36": 0,
		"36": 0x00,
		"39": 0x00,
		"90": 0x00,
	}
	if state == "stale_hit_owner_idle36":
		ram["selector_bridge_owned"] = 1
		ram["selector_bridge_flags36"] = 0x02
	elif state == "stale_whiff_owner_locked36":
		ram["selector_bridge_owned"] = 1
		ram["selector_bridge_flags36"] = 0x08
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


def clear_b457_bytes(ram: dict[str, int]) -> None:
	for key in ["CF", "D5", "D7", "C1", "03C1", "03C3", "03C4", "05D2"]:
		ram[key] = 0
	for key in ["queued_contact_byte"]:
		ram[key] = 0


def clear_pending_v82(ram: dict[str, int]) -> int:
	clear_b457_bytes(ram)
	return PENDING_CLEAR


def clear_pending_v83(ram: dict[str, int]) -> int:
	clear_b457_bytes(ram)
	drop_stale_owner(ram)
	return PENDING_CLEAR


def malformed_clear_v82(ram: dict[str, int]) -> int:
	clear_b457_bytes(ram)
	return BAD_PAYLOAD_CLEAR


def malformed_clear_v83(ram: dict[str, int]) -> int:
	clear_b457_bytes(ram)
	drop_stale_owner(ram)
	return BAD_PAYLOAD_CLEAR


def fmt(ram: dict[str, int], key: str) -> str:
	return f"{ram.get(key, 0):02X}"


def run_case(name: str, state: str, mode: str) -> list[str]:
	before = setup(state)
	ram82 = setup(state)
	ram83 = setup(state)
	if mode == "clear_pending":
		res82 = clear_pending_v82(ram82)
		res83 = clear_pending_v83(ram83)
	elif mode == "malformed_clear":
		res82 = malformed_clear_v82(ram82)
		res83 = malformed_clear_v83(ram83)
	else:
		raise ValueError(mode)
	return [
		name,
		mode,
		state,
		"yes" if bridge_pending(before) else "no",
		f"{res82:02X}", fmt(ram82, "36"), fmt(ram82, "39"), fmt(ram82, "90"),
		fmt(ram82, "selector_bridge_owned"), fmt(ram82, "selector_bridge_flags36"),
		f"{res83:02X}", fmt(ram83, "36"), fmt(ram83, "39"), fmt(ram83, "90"),
		fmt(ram83, "selector_bridge_owned"), fmt(ram83, "selector_bridge_flags36"),
		"live_bridge_preserved" if bridge_pending(before) and ram83.get("selector_bridge_owned", 0) else (
			"stale_owner_dropped" if before.get("selector_bridge_owned", 0) and not ram83.get("selector_bridge_owned", 0) else "owner_absent"
		),
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"clear_mode",
		"state_before_clear",
		"bridge_pending_before",
		"v82_result",
		"v82_36",
		"v82_39",
		"v82_90",
		"v82_bridge_owned",
		"v82_bridge_flags36",
		"v83_result",
		"v83_36",
		"v83_39",
		"v83_90",
		"v83_bridge_owned",
		"v83_bridge_flags36",
		"v83_note",
	])
	cases = [
		("clear_pending_stale_hit_owner", "clear_pending", "stale_hit_owner_idle36"),
		("clear_pending_stale_whiff_owner", "clear_pending", "stale_whiff_owner_locked36"),
		("clear_pending_live_hit_bridge", "clear_pending", "live_hit_bridge_pending"),
		("bad_payload_stale_hit_owner", "malformed_clear", "stale_hit_owner_idle36"),
		("bad_payload_no_bridge", "malformed_clear", "no_bridge"),
	]
	for name, mode, state in cases:
		writer.writerow(run_case(name, state, mode))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
