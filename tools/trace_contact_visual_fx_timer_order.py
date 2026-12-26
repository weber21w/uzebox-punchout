#!/usr/bin/env python3
"""Trace v45 visual FX timer ordering.

v44 decremented screen_flash/camera_shake after contact FX application, so a
newly queued 3-frame flash rendered as 2 on the hit frame. v45 decrements the
existing timers at the start of PO_Frame(), before any new contact FX is
consumed, so new FX values render at their full requested length.
"""

import csv
import sys


def simulate(order: str, fx_timer: int, frames: int = 7) -> list[list[int | str]]:
	value = 0
	rows: list[list[int | str]] = []
	for frame in range(frames):
		event = 1 if frame == 0 else 0
		if order == "v45_start_decay" and value != 0:
			value -= 1
		if event and value < fx_timer:
			value = fx_timer
		if order == "v44_end_decay" and value != 0:
			value -= 1
		rows.append([order, frame, event, value])
	return rows


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow(["case", "order", "frame", "event_applied", "visible_timer"])
	for case, timer in [("mac_hit_flash", 3), ("opponent_hit_shake", 5)]:
		for order in ["v44_end_decay", "v45_start_decay"]:
			for row in simulate(order, timer):
				writer.writerow([case] + row)
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
