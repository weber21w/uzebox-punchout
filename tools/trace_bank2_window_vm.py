#!/usr/bin/env python3
"""Trace the v28 bank-2 frame-code-to-window classifier."""
from __future__ import annotations

import argparse
import csv
import sys

ROWS = [
	("Von Kaiser", 0x00, [0x01, 0x02, 0x10, 0x16, 0x17, 0x40, 0x41]),
	("Great Tiger", 0x10, [0x01, 0x02, 0x10, 0x16, 0x17, 0x18, 0x19, 0x40, 0x41]),
]

CLASS_NAMES = {
	0: "none",
	1: "idle",
	2: "tell",
	3: "attack",
	4: "recover",
	5: "special",
	6: "unknown",
}

ACTION_NAMES = {
	0: "idle",
	1: "tell",
	2: "jab_left",
	3: "jab_right",
	4: "hook_left",
	5: "hook_right",
	6: "uppercut",
	9: "special",
}

FLAG_BITS = [
	(0x01, "can_be_hit"),
	(0x02, "can_hit_mac"),
	(0x04, "major_tell"),
	(0x08, "body_open"),
	(0x10, "head_open"),
	(0x20, "counter_star"),
]


def flags_text(v: int) -> str:
	items = [name for bit, name in FLAG_BITS if v & bit]
	return "+".join(items) if items else "-"


def classify(matchup: int, code: int) -> tuple[int, int, int, int]:
	code &= 0x7F
	if code == 0x01:
		return 1, 0, 0x01 | 0x08, 1
	if code == 0x02:
		return 4, 0, 0x01 | 0x08 | 0x10, 2
	if code == 0x10:
		return 2, 1, 0x01 | 0x04 | 0x08 | 0x10, 2
	if code == 0x16:
		return 3, 2, 0x02, 2
	if code == 0x17:
		return 3, 3, 0x02, 2
	if code == 0x18:
		if matchup == 0x10:
			return 5, 9, 0x02, 2
		return 3, 4, 0x02, 2
	if code == 0x19:
		if matchup == 0x10:
			return 5, 9, 0x02, 2
		return 3, 5, 0x02, 2
	if code == 0x40:
		return 2, 1, 0x01 | 0x04 | 0x08 | 0x10 | 0x20, 2
	if code == 0x41:
		return 4, 0, 0x01 | 0x08 | 0x10 | 0x20, 2
	return 6, 0, 0x01 | 0x08, 0


def rows() -> list[dict[str, str]]:
	out: list[dict[str, str]] = []
	for opponent, matchup, codes in ROWS:
		for code in codes:
			cls, action, flags, confidence = classify(matchup, code)
			out.append({
				"opponent": opponent,
				"matchup": f"{matchup:02X}",
				"frame_code": f"{code:02X}",
				"class": CLASS_NAMES[cls],
				"action": ACTION_NAMES[action],
				"flags_hex": f"{flags:02X}",
				"flags": flags_text(flags),
				"confidence": str(confidence),
			})
	return out


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument("--csv", action="store_true")
	args = ap.parse_args()

	data = rows()
	if args.csv:
		w = csv.DictWriter(sys.stdout, fieldnames=list(data[0]))
		w.writeheader()
		w.writerows(data)
		return

	for row in data:
		print(f"{row['opponent']:12s} ${row['frame_code']} {row['class']:8s} {row['action']:10s} {row['flags_hex']} {row['flags']}")


if __name__ == "__main__":
	main()
