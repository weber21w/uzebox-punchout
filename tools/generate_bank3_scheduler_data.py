#!/usr/bin/env python3
"""Generate bank-3 scheduler rows and $B196 stream windows from a Rev-A ROM.

Bank 3 contains Bald Bull demo/major/world variants plus Mr. Sandman. This
uses the same fixed-bank $B069 profile-loader model used for banks 0/1/2.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path

BANK_ID = 3
MATCHES = [
	("BULL_DEMO", 0x00, 0x9877, "Bald Bull demo/attract"),
	("SANDMAN", 0x10, 0x9CF5, "Mr. Sandman"),
	("BULL2", 0x20, 0x9937, "Bald Bull 2"),
	("BULL1", 0x30, 0x98D7, "Bald Bull 1"),
]
ROW_BASES = [0x00, 0x20, 0x40, 0x60]
STREAM_WINDOW_LEN = 96


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if len(data) < 16 or data[:4] != b"NES\x1a":
		raise SystemExit("ERROR: not an iNES ROM")
	trainer = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 16 * 1024
	return data[16 + trainer:16 + trainer + prg_size]


def fmt_array(values: list[int], per_line: int = 16) -> list[str]:
	lines: list[str] = []
	for i in range(0, len(values), per_line):
		chunk = values[i:i + per_line]
		comma = "," if i + per_line < len(values) else ""
		lines.append("\t" + ",".join(f"0x{v:02X}" for v in chunk) + comma)
	return lines


@dataclass
class BankReader:
	bank: bytes

	def rb(self, addr: int) -> int:
		if 0x8000 <= addr < 0xA000:
			return self.bank[addr - 0x8000]
		return 0

	def ru16(self, addr: int) -> int:
		return self.rb(addr) | (self.rb(addr + 1) << 8)


@dataclass
class ProfileVM:
	reader: BankReader
	script: int
	table: int
	ram: bytearray = field(default_factory=lambda: bytearray(0x800))

	def rs(self, y: int) -> int:
		return self.reader.rb((self.script + y) & 0xFFFF)

	def rt(self, y: int) -> int:
		return self.reader.rb((self.table + y) & 0xFFFF)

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
				if (opcode & 0x87) == 0:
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
						self.ram[0x0500 + dest + i] = self.reader.rb(src + i)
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
				self.script = (self.script + y) & 0xFFFF
				return "advance"
			y += 1
			a = self.rs(y)
		self.script = (self.script + y) & 0xFFFF
		return "limit"


def build_profile_rows(reader: BankReader, profile: int) -> tuple[list[list[int]], int, int]:
	script = reader.ru16(profile + 0x48)
	table = reader.ru16(profile + 0x4A)
	vm = ProfileVM(reader, script, table)
	vm.ram[0x0311] = 0xC0
	for _ in range(32):
		if vm.run_step() == "wait":
			break
	return [list(vm.ram[0x0500 + base:0x0500 + base + 16]) for base in ROW_BASES], script, table


def collect_stream_ptrs(rows_by_name: dict[str, list[list[int]]]) -> list[int]:
	ptrs: set[int] = set()
	for rows in rows_by_name.values():
		for row in rows:
			for pair in (0, 2):
				ptr = row[pair] | (row[pair + 1] << 8)
				if 0x8000 <= ptr < 0xA000:
					ptrs.add(ptr)
	return sorted(ptrs)


def emit_header() -> str:
	return '''#pragma once

#include <uzebox.h>

#define PO_BANK3_SCHED_RAM_BASE 0x0500
#define PO_BANK3_SCHED_ROW_COUNT 4
#define PO_BANK3_SCHED_ROW_SIZE 16

u8 PO_Bank3SchedulerHasData(u8 body_bank, u8 matchup);
u8 PO_Bank3SchedulerRead0500(u8 matchup, u8 offset);
void PO_Bank3SchedulerCopyInitialRam(u8 matchup, u8 *ram, u16 ram_size);
u16 PO_Bank3SchedulerReadPointer(u8 matchup, u8 selected);
'''


def emit_scheduler_source(rows_by_name: dict[str, list[list[int]]]) -> str:
	parts = [
		'#include <avr/pgmspace.h>',
		'#include "PunchOutBank3Scheduler.h"',
		'',
		'/* Generated from local Rev-A ROM by tools/generate_bank3_scheduler_data.py. */',
		'',
	]
	for name, _matchup, _profile, label in MATCHES:
		parts.append(f'static const u8 k{name}SchedulerRows[4][16] PROGMEM =')
		parts.append('{')
		for ri, row in enumerate(rows_by_name[name]):
			comma = ',' if ri != 3 else ''
			parts.append('\t{' + ','.join(f'0x{b:02X}' for b in row) + '}' + comma + f'\t/* {label}, row {ri} */')
		parts.append('};')
		parts.append('')
	parts += [
		'static const u8 (*GetRows(u8 matchup))[16]',
		'{',
		'\tswitch(matchup)',
		'\t{',
		'\t\tcase 0x10: return kSANDMANSchedulerRows;',
		'\t\tcase 0x20: return kBULL2SchedulerRows;',
		'\t\tcase 0x30: return kBULL1SchedulerRows;',
		'\t\tcase 0x00:',
		'\t\tdefault: return kBULL_DEMOSchedulerRows;',
		'\t}',
		'}',
		'',
		'u8 PO_Bank3SchedulerHasData(u8 body_bank, u8 matchup)',
		'{',
		'\tif(body_bank != 0x03)',
		'\t{',
		'\t\treturn 0;',
		'\t}',
		'\treturn (matchup == 0x00 || matchup == 0x10 || matchup == 0x20 || matchup == 0x30) ? 1 : 0;',
		'}',
		'',
		'u8 PO_Bank3SchedulerRead0500(u8 matchup, u8 offset)',
		'{',
		'\tconst u8 (*rows)[16];',
		'\tu8 row;',
		'\tu8 col;',
		'',
		'\trow = 0xFF;',
		'\tif(offset < 0x10)',
		'\t{',
		'\t\trow = 0;',
		'\t\tcol = offset;',
		'\t}',
		'\telse if(offset >= 0x20 && offset < 0x30)',
		'\t{',
		'\t\trow = 1;',
		'\t\tcol = offset - 0x20;',
		'\t}',
		'\telse if(offset >= 0x40 && offset < 0x50)',
		'\t{',
		'\t\trow = 2;',
		'\t\tcol = offset - 0x40;',
		'\t}',
		'\telse if(offset >= 0x60 && offset < 0x70)',
		'\t{',
		'\t\trow = 3;',
		'\t\tcol = offset - 0x60;',
		'\t}',
		'\telse',
		'\t{',
		'\t\treturn 0;',
		'\t}',
		'',
		'\trows = GetRows(matchup);',
		'\treturn pgm_read_byte(&rows[row][col]);',
		'}',
		'',
		'void PO_Bank3SchedulerCopyInitialRam(u8 matchup, u8 *ram, u16 ram_size)',
		'{',
		'\tu8 row;',
		'\tu8 col;',
		'\tu8 offset;',
		'',
		'\tfor(row = 0; row < PO_BANK3_SCHED_ROW_COUNT; row++)',
		'\t{',
		'\t\toffset = (u8)(row << 5);',
		'\t\tfor(col = 0; col < PO_BANK3_SCHED_ROW_SIZE; col++)',
		'\t\t{',
		'\t\t\tif((u16)(PO_BANK3_SCHED_RAM_BASE + offset + col) < ram_size)',
		'\t\t\t{',
		'\t\t\t\tram[PO_BANK3_SCHED_RAM_BASE + offset + col] = PO_Bank3SchedulerRead0500(matchup, (u8)(offset + col));',
		'\t\t\t}',
		'\t\t}',
		'\t}',
		'}',
		'',
		'u16 PO_Bank3SchedulerReadPointer(u8 matchup, u8 selected)',
		'{',
		'\tu8 base;',
		'\tu8 pair;',
		'\tu8 lo;',
		'\tu8 hi;',
		'',
		'\tbase = (u8)((selected & 0x06) << 4);',
		'\tpair = (u8)((selected & 0x01) << 1);',
		'\tlo = PO_Bank3SchedulerRead0500(matchup, (u8)(base + pair));',
		'\thi = PO_Bank3SchedulerRead0500(matchup, (u8)(base + pair + 1));',
		'\treturn (u16)lo | ((u16)hi << 8);',
		'}',
	]
	return "\n".join(parts) + "\n"


def emit_stream_header() -> str:
	return '''#pragma once

#include <uzebox.h>

u8 PO_Bank3PatternHasData(u8 body_bank, u8 matchup);
u16 PO_Bank3PatternGetInitialStreamAddr(u8 matchup);
u8 PO_Bank3PatternHasStreamAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank3PatternGetStreamLenByAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank3PatternReadByteByAddr(u8 matchup, u16 stream_addr, u8 offset);
'''


def initial_stream_for(matchup: int, rows: list[list[int]]) -> int:
	return rows[0][0] | (rows[0][1] << 8)


def emit_stream_source(reader: BankReader, rows_by_name: dict[str, list[list[int]]], ptrs: list[int]) -> str:
	parts = [
		'#include <avr/pgmspace.h>',
		'#include "PunchOutBank3Streams.h"',
		'',
		'/* Candidate $B196 stream windows reached through bank-3 $0500 scheduler rows. */',
		'',
	]
	for ptr in ptrs:
		values = [reader.rb(ptr + i) for i in range(STREAM_WINDOW_LEN)]
		parts.append(f'#define STREAM_LEN_{ptr:04X}\t{STREAM_WINDOW_LEN}')
		parts.append(f'static const u8 kStream_{ptr:04X}[STREAM_LEN_{ptr:04X}] PROGMEM =')
		parts.append('{')
		parts.extend(fmt_array(values))
		parts.append('};')
		parts.append('')
	parts += [
		'static const u8 *GetStreamPtrByAddr(u16 stream_addr)',
		'{',
		'\tswitch(stream_addr)',
		'\t{',
	]
	for ptr in ptrs:
		parts.append(f'\t\tcase 0x{ptr:04X}: return kStream_{ptr:04X};')
	parts += [
		'\t\tdefault: return 0;',
		'\t}',
		'}',
		'',
		'u8 PO_Bank3PatternHasData(u8 body_bank, u8 matchup)',
		'{',
		'\tif(body_bank != 0x03)',
		'\t{',
		'\t\treturn 0;',
		'\t}',
		'\treturn (matchup == 0x00 || matchup == 0x10 || matchup == 0x20 || matchup == 0x30) ? 1 : 0;',
		'}',
		'',
		'u16 PO_Bank3PatternGetInitialStreamAddr(u8 matchup)',
		'{',
		'\tswitch(matchup)',
		'\t{',
	]
	for name, matchup, _profile, _label in MATCHES:
		parts.append(f'\t\tcase 0x{matchup:02X}: return 0x{initial_stream_for(matchup, rows_by_name[name]):04X};')
	parts += [
		'\t\tdefault: return 0;',
		'\t}',
		'}',
		'',
		'u8 PO_Bank3PatternHasStreamAddr(u8 matchup, u16 stream_addr)',
		'{',
		'\t(void)matchup;',
		'\treturn GetStreamPtrByAddr(stream_addr) != 0 ? 1 : 0;',
		'}',
		'',
		'u8 PO_Bank3PatternGetStreamLenByAddr(u8 matchup, u16 stream_addr)',
		'{',
		'\t(void)matchup;',
		'\tswitch(stream_addr)',
		'\t{',
	]
	for ptr in ptrs:
		parts.append(f'\t\tcase 0x{ptr:04X}: return STREAM_LEN_{ptr:04X};')
	parts += [
		'\t\tdefault: return 0;',
		'\t}',
		'}',
		'',
		'u8 PO_Bank3PatternReadByteByAddr(u8 matchup, u16 stream_addr, u8 offset)',
		'{',
		'\tconst u8 *src;',
		'\tu8 len;',
		'',
		'\tlen = PO_Bank3PatternGetStreamLenByAddr(matchup, stream_addr);',
		'\tif(offset >= len)',
		'\t{',
		'\t\treturn 0;',
		'\t}',
		'\tsrc = GetStreamPtrByAddr(stream_addr);',
		'\tif(src == 0)',
		'\t{',
		'\t\treturn 0;',
		'\t}',
		'\treturn pgm_read_byte(&src[offset]);',
		'}',
	]
	return "\n".join(parts) + "\n"


def emit_docs(reader: BankReader, rows_by_name: dict[str, list[list[int]]], ptrs: list[int]) -> str:
	lines = ["# Bank-3 scheduler/stream data, v33", "", "Generated from the local Rev-A ROM by `tools/generate_bank3_scheduler_data.py`.", ""]
	for name, matchup, profile, label in MATCHES:
		lines.append(f"## {label}")
		lines.append("")
		lines.append(f"- opponent bank: `$03`")
		lines.append(f"- matchup/record offset: `${matchup:02X}`")
		lines.append(f"- profile block pointer: `${profile:04X}`")
		lines.append("")
		lines.append("```text")
		for base, row in zip(ROW_BASES, rows_by_name[name]):
			ptr0 = row[0] | (row[1] << 8)
			ptr1 = row[2] | (row[3] << 8)
			lines.append(f"base ${base:02X}: {' '.join(f'{b:02X}' for b in row)}   ptrs=${ptr0:04X}/${ptr1:04X} next=${row[4]:02X}")
		lines.append("```")
		lines.append("")
	lines.append("## Candidate stream windows")
	lines.append("")
	lines.append("```text")
	for ptr in ptrs:
		preview = [reader.rb(ptr + i) for i in range(16)]
		lines.append(f"${ptr:04X}: {' '.join(f'{b:02X}' for b in preview)}")
	lines.append("```")
	lines.append("")
	return "\n".join(lines)


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument("rom", type=Path)
	ap.add_argument("--src", type=Path, default=Path("src/PunchOutBank3Scheduler.c"))
	ap.add_argument("--hdr", type=Path, default=Path("src/PunchOutBank3Scheduler.h"))
	ap.add_argument("--streams-src", type=Path, default=Path("src/PunchOutBank3Streams.c"))
	ap.add_argument("--streams-hdr", type=Path, default=Path("src/PunchOutBank3Streams.h"))
	ap.add_argument("--doc", type=Path, default=Path("docs/bank3_scheduler_streams.md"))
	args = ap.parse_args()

	prg = read_prg(args.rom)
	reader = BankReader(prg[BANK_ID * 0x2000:(BANK_ID + 1) * 0x2000])
	rows_by_name: dict[str, list[list[int]]] = {}
	for name, _matchup, profile, _label in MATCHES:
		rows_by_name[name], _script, _table = build_profile_rows(reader, profile)
	ptrs = collect_stream_ptrs(rows_by_name)

	args.hdr.write_text(emit_header())
	args.src.write_text(emit_scheduler_source(rows_by_name))
	args.streams_hdr.write_text(emit_stream_header())
	args.streams_src.write_text(emit_stream_source(reader, rows_by_name, ptrs))
	args.doc.write_text(emit_docs(reader, rows_by_name, ptrs))


if __name__ == "__main__":
	main()
