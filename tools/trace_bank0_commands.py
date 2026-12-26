#!/usr/bin/env python3
"""Trace current bank-0 command classification from a local Rev-A ROM.

This is a validation aid for the C conversion. It does not prove exact gameplay;
it makes the current command rows, provisional class, action, flags, and duration
visible as CSV or readable text so emulator/video observations can be compared
against the transliteration layer.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

BANK0_MATCHES = [
	("Glass Joe", 0x00, 0x92B6),
	("Don Flamenco 1", 0x10, 0x92D6),
	("Don Flamenco 2", 0x20, 0x92F6),
]

GROUP_COUNT = 8
CLASS_UNKNOWN = 0
CLASS_ATTACK = 1
CLASS_TELL = 2
CLASS_RECOVER = 3
CLASS_OPEN = 4

CLASS_NAMES = {
	CLASS_UNKNOWN: "unknown",
	CLASS_ATTACK: "attack",
	CLASS_TELL: "tell",
	CLASS_RECOVER: "recover",
	CLASS_OPEN: "open",
}


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if len(data) < 16 or data[:4] != b"NES\x1a":
		raise SystemExit("ERROR: not an iNES ROM")
	trainer_size = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 16 * 1024
	return data[16 + trainer_size:16 + trainer_size + prg_size]


def clamp(v: int, lo: int, hi: int) -> int:
	return max(lo, min(hi, v))


def family_for_matchup(matchup: int) -> int:
	if matchup == 0x10:
		return 0x1A
	if matchup == 0x20:
		return 0x1C
	return 0x11


def attack_action(matchup: int, index: int) -> str:
	left = (index & 1) == 0
	if matchup == 0x00:
		return "JAB_LEFT" if left else "JAB_RIGHT"
	return "HOOK_LEFT" if left else "HOOK_RIGHT"


def classify(matchup: int, index: int, op: int, a: int, b: int, c: int) -> dict[str, object]:
	family = family_for_matchup(matchup)
	if op != family:
		return {
			"class_id": CLASS_UNKNOWN,
			"class": CLASS_NAMES[CLASS_UNKNOWN],
			"action": "IDLE",
			"duration": 16,
			"flags": "ROM_DERIVED|BANK0_PROFILE|CAN_BE_HIT|FAMILY_MISMATCH",
		}
	if c == 0x36:
		return {
			"class_id": CLASS_TELL,
			"class": CLASS_NAMES[CLASS_TELL],
			"action": "TELL",
			"duration": clamp(10 + (a & 0x1F), 12, 42),
			"flags": "ROM_DERIVED|BANK0_PROFILE|CAN_BE_HIT|BODY_OPEN|HEAD_OPEN|MAJOR_TELL|COUNTER_STAR",
		}
	if c == 0x08:
		return {
			"class_id": CLASS_RECOVER,
			"class": CLASS_NAMES[CLASS_RECOVER],
			"action": "IDLE",
			"duration": clamp(14 + (b & 0x1F), 16, 48),
			"flags": "ROM_DERIVED|BANK0_PROFILE|CAN_BE_HIT|BODY_OPEN|HEAD_OPEN",
		}
	if c == 0x8F:
		return {
			"class_id": CLASS_ATTACK,
			"class": CLASS_NAMES[CLASS_ATTACK],
			"action": attack_action(matchup, index),
			"duration": clamp(4 + ((a ^ b) & 0x0F), 5, 14),
			"flags": "ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC",
		}
	return {
		"class_id": CLASS_OPEN,
		"class": CLASS_NAMES[CLASS_OPEN],
		"action": "IDLE",
		"duration": clamp(18 + (b & 0x0F), 18, 42),
		"flags": "ROM_DERIVED|BANK0_PROFILE|CAN_BE_HIT|BODY_OPEN",
	}


def iter_rows(prg: bytes):
	bank0 = prg[:8192]
	for name, matchup, ptr3 in BANK0_MATCHES:
		base = ptr3 - 0x8000
		for index in range(GROUP_COUNT):
			op, a, b, c = bank0[base + index * 4:base + index * 4 + 4]
			row = classify(matchup, index, op, a, b, c)
			yield {
				"match": name,
				"matchup": f"{matchup:02X}",
				"index": index,
				"op": f"{op:02X}",
				"a": f"{a:02X}",
				"b": f"{b:02X}",
				"c": f"{c:02X}",
				**row,
			}


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	parser.add_argument("--csv", action="store_true")
	args = parser.parse_args()

	rows = list(iter_rows(read_prg(args.rom)))
	if args.csv:
		writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0].keys()))
		writer.writeheader()
		writer.writerows(rows)
		return

	last_match = None
	for row in rows:
		if row["match"] != last_match:
			last_match = row["match"]
			print(last_match)
		print(
			f"  {row['index']}: {row['op']} {row['a']} {row['b']} {row['c']} "
			f"class={row['class_id']}:{row['class']:<7s} "
			f"action={row['action']:<10s} dur={row['duration']:>2} flags={row['flags']}"
		)


if __name__ == "__main__":
	main()
