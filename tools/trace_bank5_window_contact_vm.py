#!/usr/bin/env python3
"""Emit a compact trace of the v36 bank-5 provisional window/contact policy."""
from __future__ import annotations

import csv
import sys

MATCHES = [
	("Piston Honda 2", 0x20),
	("Piston Honda 1", 0x30),
	("Mike Tyson / Mr. Dream", 0x40),
]
CODES = {
	0x20: [0x01,0x02,0x10,0x15,0x16,0x17,0x18,0x19,0x1A,0x1B,0x1C,0x1D,0x40,0x41],
	0x30: [0x01,0x02,0x10,0x15,0x16,0x17,0x18,0x19,0x1A,0x1B,0x1C,0x1D,0x40,0x41],
	0x40: [0x01,0x02,0x10,0x11,0x15,0x16,0x17,0x18,0x19,0x1A,0x1B,0x1C,0x1D,0x40,0x41],
}

def classify(matchup: int, code: int) -> tuple[str, str, str, str, str]:
	is_tyson = matchup == 0x40
	if code == 0x01:
		return ("idle", "idle", "body_open", "base", "base")
	if code == 0x02 or code == 0x41:
		return ("recover", "idle", "body+head_open", "base", "base")
	if code == 0x10 or code == 0x40:
		return ("tell", "tell", "major_tell counter_star body+head_open", "base", "base")
	if code in (0x15,0x16):
		return ("attack", "jab", "can_hit_mac", "base", "Honda:4/6 Tyson:8")
	if code in (0x17,0x18):
		return ("attack", "hook", "can_hit_mac", "base", "Honda:6/8 Tyson:12")
	if code in (0x19,0x1A) and is_tyson:
		return ("heavy", "uppercut", "can_hit_mac major_tell", "duck", "14")
	if code in (0x19,):
		return ("heavy", "uppercut", "can_hit_mac major_tell", "duck", "10")
	if code in (0x1A,0x1B) and not is_tyson:
		return ("rush", "special", "can_hit_mac major_tell rush", "block_or_side_dodge", "12")
	if code in (0x1B,0x1C,0x1D) and is_tyson:
		return ("special", "special", "can_hit_mac major_tell rush", "side_dodge", "18")
	return ("unknown", "idle", "body_open provisional", "base", "base")

def main() -> None:
	w = csv.writer(sys.stdout)
	w.writerow(["opponent", "matchup", "frame_code", "window", "action", "flags", "avoid_rule", "damage"])
	for label, matchup in MATCHES:
		for code in CODES[matchup]:
			w.writerow([label, f"{matchup:02X}", f"{code:02X}", *classify(matchup, code)])

if __name__ == "__main__":
	main()
