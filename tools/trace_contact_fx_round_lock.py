#!/usr/bin/env python3
"""Trace v47 contact-FX clearing when round flow locks normal fight logic.

v46 cleared stale $0322 hit-stop when a fight transitioned into a referee
count/non-fight phase. v47 applies the same round-lock cleanup to the contact
FX latch ($60/$61/$70), so stale hit sound/visual requests cannot survive until
post-getup fight logic resumes.
"""

import csv
import sys


def simulate(version: str) -> list[list[int | str]]:
	rows: list[list[int | str]] = []
	phase = "opponent_count"
	ram60 = 0x81
	ram61 = 0x48
	ram70 = 0x48
	for frame in range(5):
		before60 = ram60
		before61 = ram61
		before70 = ram70
		fight_active = 1 if phase == "fight" else 0
		normal_logic_allowed = fight_active
		fx_fired = 0
		if normal_logic_allowed != 0 and (ram60 & 0x80) != 0 and ram61 != 0:
			fx_fired = ram61
			ram60 = 0
			ram61 = 0
		if version == "v47_clear_fx_on_round_lock" and fight_active == 0:
			ram60 = 0
			ram61 = 0
			ram70 = 0
		after60 = ram60
		after61 = ram61
		after70 = ram70
		if fx_fired != 0:
			event = "stale_fx_fired"
		elif (before60, before61, before70) != (after60, after61, after70):
			event = "cleared"
		elif after60 != 0 or after61 != 0 or after70 != 0:
			event = "stale"
		else:
			event = "idle"
		rows.append([
			version,
			frame,
			phase,
			normal_logic_allowed,
			fight_active,
			f"{before60:02X}",
			f"{before61:02X}",
			f"{before70:02X}",
			f"{after60:02X}",
			f"{after61:02X}",
			f"{after70:02X}",
			f"{fx_fired:02X}",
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
		"before_60",
		"before_61",
		"before_70",
		"after_60",
		"after_61",
		"after_70",
		"fx_fired",
		"event",
	])
	for version in ["v46_stale_fx_on_round_lock", "v47_clear_fx_on_round_lock"]:
		writer.writerows(simulate(version))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
