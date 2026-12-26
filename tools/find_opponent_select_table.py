#!/usr/bin/env python3
"""Find the known opponent select table in a Punch-Out!! ROM.

The script reports offsets only. It does not extract or emit copyrighted banks.
"""

from __future__ import annotations

import argparse
from pathlib import Path

TABLE = bytes([
	0x00, 0x00,
	0x02, 0x00,
	0x05, 0x30,
	0x00, 0x10,
	0x01, 0x00,
	0x02, 0x10,
	0x03, 0x30,
	0x05, 0x20,
	0x04, 0x10,
	0x03, 0x20,
	0x00, 0x20,
	0x03, 0x10,
	0x04, 0x30,
	0x05, 0x40,
])

NAMES = [
	"Glass Joe",
	"Von Kaiser",
	"Piston Honda 1",
	"Don Flamenco 1",
	"King Hippo",
	"Great Tiger",
	"Bald Bull 1",
	"Piston Honda 2",
	"Soda Popinski",
	"Bald Bull 2",
	"Don Flamenco 2",
	"Mr. Sandman",
	"Super Macho Man",
	"Mike Tyson",
]


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	args = parser.parse_args()

	data = args.rom.read_bytes()
	if len(data) < 16 or data[:4] != b"NES\x1a":
		raise SystemExit("ERROR: not an iNES ROM")

	trainer_size = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 16 * 1024
	prg_start = 16 + trainer_size
	prg = data[prg_start:prg_start + prg_size]

	pos = prg.find(TABLE)
	if pos < 0:
		raise SystemExit("opponent select table not found")

	bank8 = pos // 8192
	bank_offset = pos % 8192

	print(f"PRG offset: 0x{pos:05X}")
	print(f"8 KB bank:  {bank8}")
	print(f"bank offs:  0x{bank_offset:04X}")
	print()
	for i, name in enumerate(NAMES):
		body = TABLE[i * 2]
		variant = TABLE[(i * 2) + 1]
		print(f"{i:02d}: body=0x{body:02X} variant=0x{variant:02X} {name}")


if __name__ == "__main__":
	main()
