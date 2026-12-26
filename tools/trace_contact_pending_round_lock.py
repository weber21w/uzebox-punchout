#!/usr/bin/env python3
"""Trace v50 B457 pending/armed-state clearing on round-flow lock.

v49 cleared stale visible contact state during count/non-fight phases, but a
queued Mac-hit B457 request could still leave the contact VM pending flag and
its arm bytes ($CF/$D5/$D7/$03C3/$03C4/$05D2) live. v50 clears that pending
B457 state while the round flow is locked, before freeze/FX/selector cleanup.
"""

import csv
import sys


def b457_frame(pending: int, cf: int, d5: int, d7: int, c3: int, c4: int) -> tuple[int, int, int, int, int, int, int, str]:
	"""Small model of the dangerous part: stale armed state can complete later."""
	write36 = 0
	if cf == 0:
		return pending, cf, d5, d7, c3, c4, write36, "idle"
	if c3 == 0:
		return pending, cf, d5, d7, c3, c4, write36, "armed_idle"
	if (d5 & 0x80) != 0:
		d5 &= 0x7F
		d7 &= 0x7F
		c3 = (c3 - 1) & 0xFF
		if c3 == 0:
			pending = 0
			write36 = 0x02
			return pending, cf, d5, d7, c3, c4, write36, "stale_b457_completed"
		return pending, cf, d5, d7, c3, c4, write36, "stale_b457_wait"
	return pending, cf, d5, d7, c3, c4, write36, "stale_armed"


def simulate(version: str) -> list[list[int | str]]:
	rows: list[list[int | str]] = []
	phase = "opponent_count"
	pending = 1
	cf = 0x01
	d5 = 0x80
	d7 = 0x80
	c1 = 0x99
	c3 = 0x01
	c4 = 0x01
	d2 = 0x01
	ram36 = 0x00
	for frame in range(5):
		before = (pending, cf, d5, d7, c1, c3, c4, d2, ram36)
		fight_active = 1 if phase == "fight" else 0
		normal_logic_allowed = fight_active
		event = "stale"
		if version == "v50_clear_pending_on_round_lock" and fight_active == 0:
			if pending != 0 or cf != 0 or d5 != 0 or d7 != 0 or c1 != 0 or c3 != 0 or c4 != 0 or d2 != 0:
				pending = 0
				cf = 0
				d5 = 0
				d7 = 0
				c1 = 0
				c3 = 0
				c4 = 0
				d2 = 0
				event = "cleared"
		elif normal_logic_allowed != 0:
			pending, cf, d5, d7, c3, c4, write36, event = b457_frame(pending, cf, d5, d7, c3, c4)
			if write36 != 0:
				ram36 = write36
		after = (pending, cf, d5, d7, c1, c3, c4, d2, ram36)
		if event == "stale" and after == (0, 0, 0, 0, 0, 0, 0, 0, ram36):
			event = "idle"
		rows.append([
			version,
			frame,
			phase,
			normal_logic_allowed,
			fight_active,
			f"{before[0]:02X}",
			f"{before[1]:02X}",
			f"{before[2]:02X}",
			f"{before[3]:02X}",
			f"{before[4]:02X}",
			f"{before[5]:02X}",
			f"{before[6]:02X}",
			f"{before[7]:02X}",
			f"{before[8]:02X}",
			f"{after[0]:02X}",
			f"{after[1]:02X}",
			f"{after[2]:02X}",
			f"{after[3]:02X}",
			f"{after[4]:02X}",
			f"{after[5]:02X}",
			f"{after[6]:02X}",
			f"{after[7]:02X}",
			f"{after[8]:02X}",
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
		"before_pending",
		"before_cf",
		"before_d5",
		"before_d7",
		"before_c1",
		"before_03c3",
		"before_03c4",
		"before_05d2",
		"before_36",
		"after_pending",
		"after_cf",
		"after_d5",
		"after_d7",
		"after_c1",
		"after_03c3",
		"after_03c4",
		"after_05d2",
		"after_36",
		"event",
	])
	for version in ["v49_stale_pending_on_round_lock", "v50_clear_pending_on_round_lock"]:
		writer.writerows(simulate(version))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
