#!/usr/bin/env python3
"""Generate bank-0 scheduler rows and pattern-stream windows from a Rev-A ROM.

This follows the fixed-bank $B069 profile loader enough to populate the initial
$0500 scheduler rows, then emits the stream windows selected by $B139.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path

BANK0_MATCHES = [
	("GLASS", 0x00, 0x9316),
	("DON1", 0x10, 0x94C3),
	("DON2", 0x20, 0x9523),
]

ROW_BASES = [0x00, 0x20, 0x40, 0x60]
STREAM_WINDOW_LEN = 96


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if len(data) < 16 or data[:4] != b"NES\x1a":
		raise SystemExit("ERROR: not an iNES ROM")
	trainer_size = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 0x4000
	return data[16 + trainer_size:16 + trainer_size + prg_size]


def read_bank(bank: bytes, addr: int) -> int:
	if addr < 0x8000 or addr >= 0xA000:
		return 0
	return bank[addr - 0x8000]


def read_u16_bank(bank: bytes, addr: int) -> int:
	return read_bank(bank, addr) | (read_bank(bank, addr + 1) << 8)


@dataclass
class ProfileVM:
	bank: bytes
	script: int
	table: int
	ram: bytearray = field(default_factory=lambda: bytearray(0x800))

	def rb(self, addr: int) -> int:
		return read_bank(self.bank, addr)

	def rs(self, y: int) -> int:
		return self.rb((self.script + y) & 0xFFFF)

	def rt(self, y: int) -> int:
		return self.rb((self.table + y) & 0xFFFF)

	def advance(self, y: int) -> None:
		self.script = (self.script + y) & 0xFFFF

	def run_step(self) -> str:
		y = 0
		a = self.rs(y)

		if a < 0xD0:
			if a != self.ram[0x0311]:
				return "wait"
			y += 1
			a = self.rs(y)

		for _ in range(16):
			y += 1
			opcode = a

			if opcode < 0xE0:
				gate = opcode & 0x87
				if gate == 0:
					count = opcode & 0x0F
					dst = self.rs(y) | (self.rs(y + 1) << 8)
					y += 2
					for i in range(count):
						self.ram[(dst + i) & 0x07FF] = self.rs(y)
						y += 1
			elif opcode < 0xF0:
				if opcode != 0xE0:
					count = opcode & 0x0F
					dst = self.rs(y) | (self.rs(y + 1) << 8)
					y += 2
					for i in range(count):
						self.ram[(dst + i) & 0x07FF] = self.rs(y)
						y += 1
			else:
				if opcode == 0xFF:
					dest = self.rs(y)
					count = self.rs(y + 1)
					table_index = self.rs(y + 2)
					y += 3
					src = self.rt(table_index) | (self.rt(table_index + 1) << 8)
					for i in range(count):
						self.ram[0x0500 + dest + i] = self.rb(src + i)
				elif opcode == 0xFE:
					dest = self.rs(y)
					value = self.rs(y + 1)
					y += 2
					self.ram[0x0500 + dest] = value
				elif opcode == 0xFD:
					dest = self.rs(y)
					self.ram[0x0500 + dest] = self.rs(y + 1)
					self.ram[0x0501 + dest] = self.rs(y + 2)
					y += 3

			a = self.rs(y)
			if a != 0:
				self.advance(y)
				return "advance"
			y += 1
			a = self.rs(y)

		self.advance(y)
		return "limit"


def build_profile_rows(bank: bytes, profile: int) -> list[list[int]]:
	script = read_u16_bank(bank, profile + 0x48)
	table = read_u16_bank(bank, profile + 0x4A)
	vm = ProfileVM(bank=bank, script=script, table=table)
	vm.ram[0x0311] = 0xC0
	for _ in range(32):
		if vm.run_step() == "wait":
			break
	return [list(vm.ram[0x0500 + base:0x0500 + base + 16]) for base in ROW_BASES]


def collect_stream_ptrs(rows_by_match: dict[str, list[list[int]]]) -> list[int]:
	ptrs: set[int] = set()
	for rows in rows_by_match.values():
		for row in rows:
			for pair in (0, 2):
				ptr = row[pair] | (row[pair + 1] << 8)
				if 0x8000 <= ptr < 0xA000:
					ptrs.add(ptr)
	return sorted(ptrs)


def fmt_array(values: list[int], per_line: int = 16) -> list[str]:
	lines = []
	for i in range(0, len(values), per_line):
		chunk = values[i:i + per_line]
		comma = "," if i + per_line < len(values) else ""
		lines.append("\t" + ",".join(f"0x{v:02X}" for v in chunk) + comma)
	return lines


def emit_docs(rows_by_match: dict[str, list[list[int]]], ptrs: list[int], bank: bytes) -> str:
	lines = ["# Bank-0 action-set scheduler data, v7", "", "Generated from the local Rev-A ROM by `tools/generate_bank0_scheduler_data.py`.", ""]
	for name, _matchup, _profile in BANK0_MATCHES:
		lines.append(f"## {name}")
		lines.append("")
		lines.append("```text")
		for base, row in zip(ROW_BASES, rows_by_match[name]):
			ptr0 = row[0] | (row[1] << 8)
			ptr1 = row[2] | (row[3] << 8)
			lines.append(f"base ${base:02X}: { ' '.join(f'{b:02X}' for b in row) }   ptrs=${ptr0:04X}/${ptr1:04X} next=${row[4]:02X}")
		lines.append("```")
		lines.append("")
	lines.append("## Stream windows")
	lines.append("")
	lines.append("```text")
	for ptr in ptrs:
		preview = [read_bank(bank, ptr + i) for i in range(16)]
		lines.append(f"${ptr:04X}: {' '.join(f'{b:02X}' for b in preview)}")
	lines.append("```")
	lines.append("")
	return "\n".join(lines)


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	parser.add_argument("--docs", action="store_true")
	args = parser.parse_args()

	prg = read_prg(args.rom)
	bank = prg[:0x2000]
	rows_by_match = {name: build_profile_rows(bank, profile) for name, _matchup, profile in BANK0_MATCHES}
	ptrs = collect_stream_ptrs(rows_by_match)

	if args.docs:
		print(emit_docs(rows_by_match, ptrs, bank))
		return

	print("/* Scheduler rows */")
	for name, _matchup, _profile in BANK0_MATCHES:
		print(f"static const u8 k{name}SchedulerRows[4][16] PROGMEM =")
		print("{")
		for ri, row in enumerate(rows_by_match[name]):
			comma = "," if ri != 3 else ""
			print("\t{" + ",".join(f"0x{b:02X}" for b in row) + "}" + comma)
		print("};\n")

	print("/* Stream windows */")
	for ptr in ptrs:
		values = [read_bank(bank, ptr + i) for i in range(STREAM_WINDOW_LEN)]
		print(f"#define STREAM_LEN_{ptr:04X}\t{STREAM_WINDOW_LEN}")
		print(f"static const u8 kStream_{ptr:04X}[STREAM_LEN_{ptr:04X}] PROGMEM =")
		print("{")
		print("\n".join(fmt_array(values)))
		print("};\n")


if __name__ == "__main__":
	main()
