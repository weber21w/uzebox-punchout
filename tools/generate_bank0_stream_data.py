#!/usr/bin/env python3
"""Generate bank-0 $B196 stream data from a Rev-A Punch-Out ROM.

This emits the small initial stream windows used by the C pattern VM. It does
not embed the full ROM; it only extracts the streams reached through the bank-0
$0500 slots identified in the fixed-bank scheduler notes.
"""

from __future__ import annotations

import argparse
from pathlib import Path

STREAMS = [
	("GLASS_0", 0x9473, 64),
	("GLASS_1", 0x949A, 64),
	("DON1_0", 0x9782, 64),
	("DON1_1", 0x9798, 96),
	("DON2_0", 0x97A2, 96),
	("DON2_1", 0x949A, 64),
]


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if data[:4] != b"NES\x1A":
		raise SystemExit("not an iNES ROM")
	prg_banks_16k = data[4]
	prg_size = prg_banks_16k * 0x4000
	return data[16:16 + prg_size]


def bank0_slice(prg: bytes, addr: int, length: int) -> bytes:
	if addr < 0x8000 or addr + length > 0xA000:
		raise ValueError(f"bank-0 address out of range: ${addr:04X}")
	off = addr - 0x8000
	return prg[off:off + length]


def emit_array(name: str, data: bytes) -> list[str]:
	lines = [f"static const u8 k{name}[] PROGMEM =", "{"]
	for i in range(0, len(data), 16):
		chunk = data[i:i + 16]
		comma = "," if i + 16 < len(data) else ""
		lines.append("\t" + ",".join(f"0x{b:02X}" for b in chunk) + comma)
	lines.append("};")
	return lines


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	args = parser.parse_args()
	prg = read_prg(args.rom)
	for name, addr, length in STREAMS:
		data = bank0_slice(prg, addr, length)
		print(f"/* {name} ${addr:04X} len={length} */")
		print("\n".join(emit_array(name, data)))
		print()


if __name__ == "__main__":
	main()
