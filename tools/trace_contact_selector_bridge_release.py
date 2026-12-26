#!/usr/bin/env python3
"""Trace v55 active-fight selector bridge ownership release.

v54 tracked the opponent hit/whiff selector bridge so round-lock cleanup could
clear the sidecar $39/$90 seed bytes only while the bridge was still pending.
However, when the action-set VM consumed the bridge during normal fight logic,
ownership was not dropped until a later round-lock cleanup happened.

v55 drops contact ownership as soon as $36 no longer matches the bridge-seeded
pending selector request. That prevents a later count/get-up transition from
mistaking unrelated $39/$90 scheduler values for bridge-owned sidecar state.
"""

import csv
import sys


def selected_for_36(ram36: int) -> int:
	if ram36 & 0x80:
		return 0xFF
	if ram36 & 0x01:
		return 0x01
	if ram36 & 0x02:
		return 0x07
	if ram36 & 0x04:
		return 0x06
	if ram36 & 0x08:
		return 0x02
	return 0xFF


def simulate(case: str, v55: bool) -> list[list[int | str]]:
	ram36 = 0x02
	ram39 = 0x01
	ram90 = 0x01
	owned = 1
	owned_flags36 = 0x02
	rows: list[list[int | str]] = []
	phase = "fight"
	for frame in range(4):
		before36 = ram36
		before39 = ram39
		before90 = ram90
		before_owned = owned
		before_owned_flags = owned_flags36
		selected = 0xFF
		event = "idle"
		if phase == "fight":
			selected = selected_for_36(ram36)
			if selected != 0xFF:
				# PO_ActionSetVM_Select() locks $36 and seeds the selected stream.
				ram36 = 0x80
				ram39 = 0x01
				ram90 = 0x01
				event = "actionset_consumed_bridge"
				if v55 and owned:
					owned = 0
					owned_flags36 = 0
					event = "actionset_consumed_bridge_released"
		else:
			if frame == 2:
				# Model later non-contact code clearing $36 while preserving current
				# scheduler cadence values. v54 can still believe the bridge owns
				# those sidecar bytes; v55 already dropped ownership.
				ram36 = 0x00
				ram39 = 0x01
				ram90 = 0x01
				event = "selector_lock_cleared_elsewhere"
			elif owned and (ram36 & 0x80) == 0 and (not v55 or ram36 == owned_flags36):
				if ram36 & 0x0F:
					ram36 = 0x00
				if ram39 == 0x01:
					ram39 = 0x00
				if ram90 == 0x01:
					ram90 = 0x00
				owned = 0
				owned_flags36 = 0
				event = "round_lock_cleared_as_bridge_owned"
			elif owned and ((ram36 & 0x80) != 0 or (v55 and ram36 != owned_flags36)):
				owned = 0
				owned_flags36 = 0
				event = "ownership_dropped_no_clear"
		rows.append([
			case,
			frame,
			phase,
			f"{before36:02X}",
			f"{before39:02X}",
			f"{before90:02X}",
			before_owned,
			f"{before_owned_flags:02X}",
			f"{ram36:02X}",
			f"{ram39:02X}",
			f"{ram90:02X}",
			owned,
			f"{owned_flags36:02X}",
			f"{selected:02X}",
			event,
		])
		if frame == 0:
			phase = "opponent_count"
	return rows


def simulate_mismatched_lowbit(case: str, v55: bool) -> list[list[int | str]]:
	# Bridge originally wrote $36=$02, but another selector source overwrote the
	# low-bit request before round-lock cleanup got to run.
	ram36 = 0x04
	ram39 = 0x01
	ram90 = 0x01
	owned = 1
	owned_flags36 = 0x02
	rows: list[list[int | str]] = []
	before36 = ram36
	before39 = ram39
	before90 = ram90
	before_owned = owned
	before_owned_flags = owned_flags36
	selected = 0xFF
	if owned and (ram36 & 0x80) == 0 and (not v55 or ram36 == owned_flags36):
		if ram36 & 0x0F:
			ram36 = 0x00
		if ram39 == 0x01:
			ram39 = 0x00
		if ram90 == 0x01:
			ram90 = 0x00
		owned = 0
		owned_flags36 = 0
		event = "round_lock_cleared_as_bridge_owned"
	else:
		if (ram36 & 0x80) == 0 and (ram36 & 0x0F):
			ram36 = 0x00
		if owned and ((ram36 & 0x80) != 0 or (v55 and before36 != owned_flags36)):
			owned = 0
			owned_flags36 = 0
		event = "mismatched_selector_clear_sidecar_preserved" if v55 else "idle"
	rows.append([
		case,
		0,
		"opponent_count",
		f"{before36:02X}",
		f"{before39:02X}",
		f"{before90:02X}",
		before_owned,
		f"{before_owned_flags:02X}",
		f"{ram36:02X}",
		f"{ram39:02X}",
		f"{ram90:02X}",
		owned,
		f"{owned_flags36:02X}",
		f"{selected:02X}",
		event,
	])
	return rows


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"frame",
		"phase",
		"before_36",
		"before_39",
		"before_90",
		"before_owned",
		"before_owned_flags36",
		"after_36",
		"after_39",
		"after_90",
		"after_owned",
		"after_owned_flags36",
		"selected_action_set",
		"event",
	])
	writer.writerows(simulate("v54_late_round_lock_ownership", False))
	writer.writerows(simulate("v55_release_on_actionset_consume", True))
	writer.writerows(simulate_mismatched_lowbit("v54_mismatched_lowbit_clears_sidecar", False))
	writer.writerows(simulate_mismatched_lowbit("v55_mismatched_lowbit_preserves_sidecar", True))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
