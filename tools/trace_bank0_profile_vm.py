#!/usr/bin/env python3
"""Trace the fixed-bank $B069 profile-script interpreter for bank-0 matches.

This reads a local Rev-A ROM and simulates the small scheduler/profile VM that
uses the two pointers copied from `ptr4 + $48` into zero-page $31/$32 and
$33/$34. It does not dump the ROM; it reports each interpreted command and the
scheduler RAM effects.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path

BANK0_MATCHES = [
	("Glass Joe", 0x9316),
	("Don Flamenco 1", 0x94C3),
	("Don Flamenco 2", 0x9523),
]

RESULT_NAMES = {
	"wait": "wait-marker",
	"copy0500": "copy $0500",
	"write0500": "write $0500",
	"writeabs": "write abs",
	"advance": "advance/gate",
	"limit": "limit",
}


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if len(data) < 16 or data[:4] != b"NES\x1a":
		raise SystemExit("ERROR: not an iNES ROM")
	trainer_size = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 16 * 1024
	return data[16 + trainer_size:16 + trainer_size + prg_size]


def bank_slice(prg: bytes, bank: int) -> bytes:
	return prg[bank * 8192:(bank + 1) * 8192]


def read_bank(bank: bytes, addr: int) -> int:
	if addr < 0x8000 or addr > 0x9FFF:
		return 0
	return bank[addr - 0x8000]


def read_u16_bank(bank: bytes, addr: int) -> int:
	return read_bank(bank, addr) | (read_bank(bank, addr + 1) << 8)


@dataclass
class TraceEvent:
	step: int
	addr: int
	marker: int
	opcode: int
	result: str
	dest: int = 0
	count: int = 0
	src: int = 0
	dst: int = 0
	gate37: int = 0
	preview: list[int] = field(default_factory=list)


@dataclass
class ProfileVM:
	bank: bytes
	script: int
	table: int
	ram: bytearray = field(default_factory=lambda: bytearray(0x800))
	gate37: int = 0

	def rb(self, addr: int) -> int:
		return read_bank(self.bank, addr)

	def rs(self, y: int) -> int:
		return self.rb((self.script + y) & 0xFFFF)

	def rt(self, y: int) -> int:
		return self.rb((self.table + y) & 0xFFFF)

	def advance(self, y: int) -> None:
		self.script = (self.script + y) & 0xFFFF

	def write_ram(self, addr: int, value: int) -> None:
		if 0 <= addr < len(self.ram):
			self.ram[addr] = value & 0xFF

	def run_step(self, step: int) -> TraceEvent:
		y = 0
		a = self.rs(y)
		marker = a
		start = self.script

		if a < 0xD0:
			if a != self.ram[0x0311]:
				return TraceEvent(step, start, marker, a, "wait")
			y += 1
			a = self.rs(y)

		last = TraceEvent(step, start, marker, a, "advance")
		loops = 0
		while loops < 8:
			loops += 1
			y += 1
			opcode = a
			last = TraceEvent(step, start, marker, opcode, "advance")

			if opcode < 0xE0:
				self.gate37 = opcode & 0x87
				if self.gate37 == 0:
					count = opcode & 0x0F
					dst = self.rs(y) | (self.rs(y + 1) << 8)
					y += 2
					for i in range(count):
						self.write_ram(dst + i, self.rs(y))
						y += 1
					last = TraceEvent(step, start, marker, opcode, "writeabs", count=count, dst=dst, gate37=self.gate37)
				else:
					last.gate37 = self.gate37
			elif opcode < 0xF0:
				if opcode == 0xE0:
					last = TraceEvent(step, start, marker, opcode, "advance")
				else:
					count = opcode & 0x0F
					dst = self.rs(y) | (self.rs(y + 1) << 8)
					y += 2
					for i in range(count):
						self.write_ram(dst + i, self.rs(y))
						y += 1
					last = TraceEvent(step, start, marker, opcode, "writeabs", count=count, dst=dst)
			else:
				if opcode == 0xFF:
					dest = self.rs(y)
					count = self.rs(y + 1)
					table_index = self.rs(y + 2)
					y += 3
					src = self.rt(table_index) | (self.rt(table_index + 1) << 8)
					for i in range(count):
						self.write_ram(0x0500 + dest + i, self.rb(src + i))
					last = TraceEvent(step, start, marker, opcode, "copy0500", dest=dest, count=count, src=src, dst=0x0500 + dest, preview=list(self.ram[0x0500 + dest:0x0500 + dest + min(count, 8)]))
				elif opcode == 0xFE:
					dest = self.rs(y)
					value = self.rs(y + 1)
					y += 2
					self.write_ram(0x0500 + dest, value)
					last = TraceEvent(step, start, marker, opcode, "write0500", dest=dest, count=1, src=self.script + y - 1, dst=0x0500 + dest, preview=[value])
				elif opcode == 0xFD:
					dest = self.rs(y)
					values = [self.rs(y + 1), self.rs(y + 2)]
					y += 3
					self.write_ram(0x0500 + dest, values[0])
					self.write_ram(0x0501 + dest, values[1])
					last = TraceEvent(step, start, marker, opcode, "write0500", dest=dest, count=2, src=self.script + y - 2, dst=0x0500 + dest, preview=values)
				else:
					last = TraceEvent(step, start, marker, opcode, "advance")

			a = self.rs(y)
			if a != 0:
				self.advance(y)
				return last
			y += 1
			a = self.rs(y)

		self.advance(y)
		return TraceEvent(step, start, marker, a, "limit")


def fmt_bytes(values: list[int]) -> str:
	return " ".join(f"{v:02X}" for v in values)


def emit_trace(bank: bytes, name: str, profile: int, steps: int) -> list[str]:
	script = read_u16_bank(bank, profile + 0x48)
	table = read_u16_bank(bank, profile + 0x4A)
	vm = ProfileVM(bank=bank, script=script, table=table)
	vm.ram[0x0311] = 0xC0
	lines = []
	lines.append(f"## {name}")
	lines.append("")
	lines.append(f"profile=${profile:04X} script=$31=${script:04X} table=$33=${table:04X}")
	lines.append("")
	lines.append("```text")
	for step in range(steps):
		ev = vm.run_step(step)
		preview = f" data={fmt_bytes(ev.preview)}" if ev.preview else ""
		if ev.result in ("copy0500", "write0500"):
			lines.append(f"{step:02d} pc={ev.addr:04X} mark={ev.marker:02X} op={ev.opcode:02X} {RESULT_NAMES[ev.result]:12} dst=${ev.dst:04X} count={ev.count:02d} src=${ev.src:04X}{preview}")
		elif ev.result == "writeabs":
			lines.append(f"{step:02d} pc={ev.addr:04X} mark={ev.marker:02X} op={ev.opcode:02X} {RESULT_NAMES[ev.result]:12} dst=${ev.dst:04X} count={ev.count:02d}")
		else:
			lines.append(f"{step:02d} pc={ev.addr:04X} mark={ev.marker:02X} op={ev.opcode:02X} {RESULT_NAMES.get(ev.result, ev.result):12} gate37=${ev.gate37:02X}")
	lines.append("```")
	lines.append("")
	lines.append("`$0500` first 32 bytes after trace:")
	lines.append("")
	lines.append("```text")
	lines.append(fmt_bytes(list(vm.ram[0x0500:0x0520])))
	lines.append("```")
	lines.append("")
	return lines


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	parser.add_argument("--steps", type=int, default=16)
	parser.add_argument("--markdown", action="store_true")
	args = parser.parse_args()
	prg = read_prg(args.rom)
	bank = bank_slice(prg, 0)
	lines = ["# Bank-0 profile VM trace", "", "This simulates the fixed-bank `$B069` profile-script interpreter using a local Rev-A ROM.", ""]
	for name, profile in BANK0_MATCHES:
		lines.extend(emit_trace(bank, name, profile, args.steps))
	print("\n".join(lines))


if __name__ == "__main__":
	main()
