#!/usr/bin/env python3
"""Trace v46 contact-freeze clearing when round flow locks normal fight logic.

Before v46, a knockout hit could complete the contact VM, arm $0322, and then
enter a referee count phase. Because normal fight logic is locked during the
count, $0322 would not tick down and could carry into the post-getup fight.
v46 clears contact freeze when round flow has left the active fight phase.
"""

import csv
import sys


def simulate(version: str, initial_freeze: int = 6) -> list[list[int | str]]:
	rows: list[list[int | str]] = []
	freeze = initial_freeze
	phase = "opponent_count"
	for frame in range(5):
		before = freeze
		fight_active = 1 if phase == "fight" else 0
		normal_logic_allowed = fight_active
		if version == "v46_clear_on_round_lock" and fight_active == 0:
			freeze = 0
		after = freeze
		rows.append([
			version,
			frame,
			phase,
			normal_logic_allowed,
			fight_active,
			before,
			after,
			"cleared" if before != 0 and after == 0 else "stale" if after != 0 else "idle",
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
		"0322_before",
		"0322_after",
		"event",
	])
	for version in ["v45_stale_on_round_lock", "v46_clear_on_round_lock"]:
		writer.writerows(simulate(version))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
