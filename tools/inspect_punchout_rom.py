#!/usr/bin/env python3
"""Inspect a Punch-Out!! iNES ROM without dumping copyrighted data."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path


def read_ines(path: Path) -> tuple[bytes, bytes, bytes]:
	data = path.read_bytes()
	if len(data) < 16 or data[:4] != b"NES\x1a":
		raise SystemExit("ERROR: not an iNES ROM")

	prg_size = data[4] * 16 * 1024
	chr_size = data[5] * 8 * 1024
	trainer_size = 512 if (data[6] & 0x04) else 0
	prg_start = 16 + trainer_size
	chr_start = prg_start + prg_size
	prg = data[prg_start:chr_start]
	chr_rom = data[chr_start:chr_start + chr_size]
	return data[:16], prg, chr_rom


def mapper(header: bytes) -> int:
	return (header[6] >> 4) | (header[7] & 0xF0)


def mirroring(header: bytes) -> str:
	if header[6] & 0x08:
		return "four-screen"
	if header[6] & 0x01:
		return "vertical"
	return "horizontal"


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	args = parser.parse_args()

	header, prg, chr_rom = read_ines(args.rom)

	print(f"file: {args.rom}")
	print(f"mapper: {mapper(header)}")
	print(f"mirroring: {mirroring(header)}")
	print(f"prg_size: {len(prg)} bytes")
	print(f"chr_size: {len(chr_rom)} bytes")
	print(f"prg_16k_banks: {header[4]}")
	print(f"chr_8k_banks: {header[5]}")
	print(f"trainer: {'yes' if header[6] & 0x04 else 'no'}")
	print()
	print("8 KB PRG bank hashes:")
	for bank_id in range(0, len(prg) // 8192):
		bank = prg[bank_id * 8192:(bank_id + 1) * 8192]
		digest = hashlib.sha1(bank).hexdigest()[:12]
		print(f"  bank {bank_id:02d}: sha1={digest} first={bank[:4].hex()} last={bank[-4:].hex()}")

	if len(prg) >= 6:
		vectors = prg[-6:]
		nmi = vectors[0] | (vectors[1] << 8)
		reset = vectors[2] | (vectors[3] << 8)
		irq = vectors[4] | (vectors[5] << 8)
		print()
		print("vectors from final PRG bytes:")
		print(f"  nmi:   ${nmi:04X}")
		print(f"  reset: ${reset:04X}")
		print(f"  irq:   ${irq:04X}")


if __name__ == "__main__":
	main()
