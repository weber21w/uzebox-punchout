#!/usr/bin/env python3
"""Trace v54 selector-bridge sidecar cleanup during round-flow lock.

v49 cleared pending contact-owned $36 selector bits during count/non-fight
phases. The opponent whiff/hit bridge also seeds $37/$39/$90. v54 clears
those sidecar bytes only while the bridge request is still pending and only if
$39/$90 still contain the exact bridge seed values.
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


def simulate(case: str, v54: bool, consumed_before_lock: bool = False, scheduler_changed: bool = False) -> list[list[int | str]]:
	rows: list[list[int | str]] = []
	phase = "opponent_count"
	ram36 = 0x02
	ram37 = 0x00
	ram39 = 0x01
	ram90 = 0x01
	owned = 1
	if consumed_before_lock:
		ram36 = 0x80
	if scheduler_changed:
		ram39 = 0x04
		ram90 = 0x35
	for frame in range(5):
		before36 = ram36
		before37 = ram37
		before39 = ram39
		before90 = ram90
		before_owned = owned
		fight_active = 1 if phase == "fight" else 0
		normal_logic_allowed = fight_active
		selected = 0xFF
		event = "stale"
		if normal_logic_allowed:
			selected = selected_for_36(ram36)
			if selected != 0xFF:
				ram36 = 0x80
				owned = 0
				event = "stale_selector_consumed"
		elif v54 and fight_active == 0:
			bridge_pending = 1 if owned and (ram36 & 0x80) == 0 else 0
			if (ram36 & 0x80) == 0 and (ram36 & 0x0F) != 0:
				ram36 = 0x00
				event = "cleared_36"
			if bridge_pending:
				if ram39 == 0x01:
					ram39 = 0x00
				if ram90 == 0x01:
					ram90 = 0x00
				owned = 0
				event = "cleared_bridge_sidecar"
			elif ram36 & 0x80:
				if owned:
					event = "locked_request_left_alone"
				else:
					event = "idle"
				owned = 0
		elif not v54 and fight_active == 0:
			if (ram36 & 0x80) == 0 and (ram36 & 0x0F) != 0:
				ram36 = 0x00
				event = "cleared_36_only"
		if event == "stale" and (ram36 & 0x80) != 0 and not owned:
			event = "locked_idle"
		elif event == "stale" and ram36 == 0 and (not owned):
			event = "idle"
		elif event == "stale" and ram36 == 0 and ram39 == 0 and ram90 == 0:
			event = "idle"
		rows.append([
			case,
			frame,
			phase,
			normal_logic_allowed,
			fight_active,
			f"{before36:02X}",
			f"{before37:02X}",
			f"{before39:02X}",
			f"{before90:02X}",
			before_owned,
			f"{ram36:02X}",
			f"{ram37:02X}",
			f"{ram39:02X}",
			f"{ram90:02X}",
			owned,
			f"{selected:02X}",
			event,
		])
		if frame == 3:
			phase = "fight"
	return rows


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"frame",
		"round_phase",
		"normal_logic_allowed",
		"fight_active",
		"before_36",
		"before_37",
		"before_39",
		"before_90",
		"before_owned",
		"after_36",
		"after_37",
		"after_39",
		"after_90",
		"after_owned",
		"selected_action_set",
		"event",
	])
	writer.writerows(simulate("v53_clear_36_only", False))
	writer.writerows(simulate("v54_clear_selector_bridge_sidecar", True))
	writer.writerows(simulate("v54_locked_request_left_alone", True, consumed_before_lock=True))
	writer.writerows(simulate("v54_scheduler_changed_left_alone", True, scheduler_changed=True))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
