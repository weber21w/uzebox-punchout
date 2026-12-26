#!/usr/bin/env python3
"""Extract Punch-Out!! opponent header records from a local ROM.

The output is analysis text only. It reports small pointer metadata used as
anchors for later C transliteration. It does not emit PRG/CHR bank dumps.
"""

from __future__ import annotations

import argparse
from pathlib import Path

MATCHES = [
	("Glass Joe", 0x00, 0x00),
	("Von Kaiser", 0x02, 0x00),
	("Piston Honda 1", 0x05, 0x30),
	("Don Flamenco 1", 0x00, 0x10),
	("King Hippo", 0x01, 0x00),
	("Great Tiger", 0x02, 0x10),
	("Bald Bull 1", 0x03, 0x30),
	("Piston Honda 2", 0x05, 0x20),
	("Soda Popinski", 0x04, 0x10),
	("Bald Bull 2", 0x03, 0x20),
	("Don Flamenco 2", 0x00, 0x20),
	("Mr. Sandman", 0x03, 0x10),
	("Super Macho Man", 0x04, 0x30),
	("Mike Tyson", 0x05, 0x40),
	("Bald Bull demo/attract", 0x03, 0x00),
]


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if len(data) < 16 or data[:4] != b"NES\x1a":
		raise SystemExit("ERROR: not an iNES ROM")

	trainer_size = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 16 * 1024
	prg_start = 16 + trainer_size
	return data[prg_start:prg_start + prg_size]


def le16(buf: bytes, off: int) -> int:
	return buf[off] | (buf[off + 1] << 8)


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	parser.add_argument("--c", action="store_true", help="emit C initializer rows")
	args = parser.parse_args()

	prg = read_prg(args.rom)
	if len(prg) < 6 * 8192:
		raise SystemExit("ERROR: PRG is too small for Punch-Out!! opponent banks")

	for index, (name, bank_id, record_offset) in enumerate(MATCHES):
		bank = prg[bank_id * 8192:(bank_id + 1) * 8192]
		record = bank[record_offset:record_offset + 16]
		ptrs = [le16(record, i) for i in (0, 2, 4, 6, 14)]
		if args.c:
			print(
				f"\t{{0x{bank_id:02X}, 0x{record_offset:02X}, "
				f"0x{ptrs[0]:04X}, 0x{ptrs[1]:04X}, 0x{ptrs[2]:04X}, "
				f"0x{ptrs[3]:04X}, 0x{ptrs[4]:04X}}},\t/* {name} */"
			)
		else:
			ptr_text = " ".join(f"${p:04X}" for p in ptrs)
			hex_bytes = record.hex(" ").upper()
			print(f"{index:02d} {name:16s} bank={bank_id:02d} rec=${record_offset:02X} ptrs={ptr_text}")
			print(f"   record: {hex_bytes}")


if __name__ == "__main__":
	main()
