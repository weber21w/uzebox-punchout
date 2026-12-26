#!/usr/bin/env python3
"""Trace v49 contact selector cleanup when round flow locks fight logic.

v46/v47 cleared stale hit-stop and FX state during referee count/non-fight
phases. v49 also clears pending low-bit contact selector requests in $36, so
an opponent knockdown/contact transition cannot leave a stale hit-reaction
selector to be consumed after get-up.
"""

import csv
import sys


def simulate(version: str, initial_36: int = 0x02) -> list[list[int | str]]:
	rows: list[list[int | str]] = []
	phase = "opponent_count"
	ram36 = initial_36
	ram37 = 0x00
	for frame in range(5):
		before36 = ram36
		before37 = ram37
		fight_active = 1 if phase == "fight" else 0
		normal_logic_allowed = fight_active
		selected = 0xFF
		if normal_logic_allowed != 0 and (ram36 & 0x80) == 0:
			if (ram36 & 0x01) != 0:
				selected = 0x01
			elif (ram36 & 0x02) != 0:
				selected = 0x07
			elif (ram36 & 0x04) != 0:
				selected = 0x06
			elif (ram36 & 0x08) != 0:
				selected = 0x02
			if selected != 0xFF:
				ram36 = 0x80
				ram37 = 0x00
		if version == "v49_clear_selector_on_round_lock" and fight_active == 0:
			if (ram36 & 0x80) == 0 and (ram36 & 0x0F) != 0:
				ram36 = 0x00
		after36 = ram36
		after37 = ram37
		if selected != 0xFF:
			event = "stale_selector_consumed"
		elif before36 != after36 or before37 != after37:
			event = "cleared"
		elif (after36 & 0x0F) != 0 and (after36 & 0x80) == 0:
			event = "stale"
		else:
			event = "idle"
		rows.append([
			version,
			frame,
			phase,
			normal_logic_allowed,
			fight_active,
			f"{before36:02X}",
			f"{before37:02X}",
			f"{after36:02X}",
			f"{after37:02X}",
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
		"after_36",
		"after_37",
		"selected_action_set",
		"event",
	])
	for version in ["v48_stale_selector_on_round_lock", "v49_clear_selector_on_round_lock"]:
		writer.writerows(simulate(version))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
