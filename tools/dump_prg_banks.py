#!/usr/bin/env python3
"""Split PRG ROM into private local 8 KB banks.

This is for analysis only. Do not distribute dumped banks.
"""

from __future__ import annotations

import argparse
from pathlib import Path


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	parser.add_argument("out_dir", type=Path)
	args = parser.parse_args()

	data = args.rom.read_bytes()
	if len(data) < 16 or data[:4] != b"NES\x1a":
		raise SystemExit("ERROR: not an iNES ROM")

	trainer_size = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 16 * 1024
	prg_start = 16 + trainer_size
	prg = data[prg_start:prg_start + prg_size]

	args.out_dir.mkdir(parents=True, exist_ok=True)
	for bank_id in range(0, len(prg) // 8192):
		bank = prg[bank_id * 8192:(bank_id + 1) * 8192]
		out = args.out_dir / f"prg_bank_{bank_id:02d}.bin"
		out.write_bytes(bank)
		print(out)


if __name__ == "__main__":
	main()
