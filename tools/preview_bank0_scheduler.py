#!/usr/bin/env python3
"""Preview the current v4 bank-0 scheduler interpretation from a local ROM.

This mirrors the conservative PO_Bank0DecodeCommand()/PO_Bank0BuildEvent()
mapping. It is a debugging helper, not proof of exact original behavior.
"""

from __future__ import annotations

import argparse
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


def action_for(matchup: int, index: int, op: int, a: int, b: int, c: int) -> tuple[int, str, int, str]:
	if op != family_for_matchup(matchup):
		return (CLASS_UNKNOWN, "IDLE", 16, "CAN_BE_HIT|FAMILY_MISMATCH")
	if c == 0x36:
		return (CLASS_TELL, "TELL", clamp(10 + (a & 0x1F), 12, 42), "CAN_BE_HIT|BODY_OPEN|HEAD_OPEN|MAJOR_TELL|COUNTER_STAR|ROM_DERIVED")
	if c == 0x08:
		return (CLASS_RECOVER, "IDLE/RECOVER", clamp(14 + (b & 0x1F), 16, 48), "CAN_BE_HIT|BODY_OPEN|HEAD_OPEN|ROM_DERIVED")
	if c == 0x8F:
		duration = clamp(4 + ((a ^ b) & 0x0F), 5, 14)
		left = (index & 1) == 0
		if matchup == 0x00:
			return (CLASS_ATTACK, "JAB_LEFT" if left else "JAB_RIGHT", duration, "CAN_HIT_MAC|ROM_DERIVED")
		return (CLASS_ATTACK, "HOOK_LEFT" if left else "HOOK_RIGHT", duration, "CAN_HIT_MAC|ROM_DERIVED")
	return (CLASS_OPEN, "IDLE/OPEN", clamp(18 + (b & 0x0F), 18, 42), "CAN_BE_HIT|BODY_OPEN|ROM_DERIVED")


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	args = parser.parse_args()
	prg = read_prg(args.rom)
	bank0 = prg[:8192]
	for name, matchup, ptr3 in BANK0_MATCHES:
		print(name)
		base = ptr3 - 0x8000
		for i in range(GROUP_COUNT):
			op, a, b, c = bank0[base + i * 4:base + i * 4 + 4]
			cmd_class, action, duration, flags = action_for(matchup, i, op, a, b, c)
			print(f"  {i}: {op:02X} {a:02X} {b:02X} {c:02X} -> cls={cmd_class} {action:12s} {duration:2d}f {flags}")
		print()


if __name__ == "__main__":
	main()
