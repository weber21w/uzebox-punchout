#!/usr/bin/env python3
"""Generate bank-3 C550 frame-command bindings from a Rev-A ROM.

Bank 3 uses the opponent-bank ptr1/ptr2 frame-command tables for Bald Bull
variants and Mr. Sandman. The runtime binding is conservative: common control
codes plus normalized $B196 frame-code emissions from generated bank-3 streams.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass, field
from pathlib import Path

BANK_ID = 3
MATCHES = [
	("BULL_DEMO", "Bald Bull demo", 0x00, 0x8D1A, 0x8D50, 0x9877),
	("SANDMAN", "Mr. Sandman", 0x10, 0x8D8E, 0x8DCE, 0x9CF5),
	("BULL2", "Bald Bull 2", 0x20, 0x8D54, 0x8D8A, 0x9937),
	("BULL1", "Bald Bull 1", 0x30, 0x8D1A, 0x8D50, 0x98D7),
]
ROW_BASES = [0x00, 0x20, 0x40, 0x60]
COMMON_CODES = {0x01, 0x02, 0x10, 0x40, 0x41}
STREAM_WINDOW = 96
TABLE_COUNT = 64


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if len(data) < 16 or data[:4] != b"NES\x1a":
		raise SystemExit("ERROR: not an iNES ROM")
	trainer = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 16 * 1024
	return data[16 + trainer:16 + trainer + prg_size]


def bank_addr(addr: int) -> int:
	if not (0x8000 <= addr <= 0x9FFF):
		raise ValueError(f"bank-3 address out of range: ${addr:04X}")
	return addr - 0x8000


def rb(bank: bytes, addr: int) -> int:
	if 0x8000 <= addr < 0xA000:
		return bank[addr - 0x8000]
	return 0


def ru16(bank: bytes, addr: int) -> int:
	return rb(bank, addr) | (rb(bank, addr + 1) << 8)


def ptr_table(bank: bytes, addr: int) -> list[int]:
	base = bank_addr(addr)
	out: list[int] = []
	for i in range(TABLE_COUNT):
		p = base + i * 2
		lo = bank[p] if p < len(bank) else 0
		hi = bank[p + 1] if p + 1 < len(bank) else 0
		out.append(lo | (hi << 8))
	return out


def table_ptr_for_code(bank: bytes, lo_table: int, hi_table: int, frame_code: int) -> int:
	table = hi_table if frame_code >= 0x40 else lo_table
	index = frame_code & 0x3F
	base = bank_addr(table) + index * 2
	return bank[base] | (bank[base + 1] << 8)


def plausible_stream_ptr(v: int) -> bool:
	return 0x8000 <= v <= 0x9FFF


@dataclass
class ProfileVM:
	bank: bytes
	script: int
	table: int
	ram: bytearray = field(default_factory=lambda: bytearray(0x800))

	def rs(self, y: int) -> int:
		return rb(self.bank, (self.script + y) & 0xFFFF)

	def rt(self, y: int) -> int:
		return rb(self.bank, (self.table + y) & 0xFFFF)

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
						self.ram[0x0500 + dest + i] = rb(self.bank, src + i)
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


def profile_rows(bank: bytes, profile: int) -> list[list[int]]:
	vm = ProfileVM(bank, ru16(bank, profile + 0x48), ru16(bank, profile + 0x4A))
	vm.ram[0x0311] = 0xC0
	for _ in range(32):
		if vm.run_step() == "wait":
			break
	return [list(vm.ram[0x0500 + base:0x0500 + base + 16]) for base in ROW_BASES]


def scheduler_streams_by_match(bank: bytes) -> dict[int, list[int]]:
	out: dict[int, list[int]] = {}
	for _name, _label, matchup, _lo, _hi, profile in MATCHES:
		ptrs: set[int] = set()
		for row in profile_rows(bank, profile):
			for pair in (0, 2):
				ptr = row[pair] | (row[pair + 1] << 8)
				if plausible_stream_ptr(ptr):
					ptrs.add(ptr)
		out[matchup] = sorted(ptrs)
	return out


def normalized_for_c550(raw_code: int) -> int:
	return raw_code & 0x7F if (raw_code & 0x80) != 0 else raw_code


def walk_stream(bank: bytes, stream_addr: int) -> set[int]:
	data = bytes(rb(bank, stream_addr + i) for i in range(STREAM_WINDOW))
	stack = [0]
	seen: set[int] = set()
	codes: set[int] = set()
	while stack:
		off = stack.pop()
		if off in seen or off >= len(data):
			continue
		seen.add(off)
		op = data[off]
		if op == 0x00:
			continue
		hi = op >> 4
		lo = op & 0x0F
		def add(next_off: int) -> None:
			if 0 <= next_off < len(data):
				stack.append(next_off)
		if op < 0x80:
			if hi == 0:
				if off + 1 < len(data):
					raw = data[off + 1]
					if 0x90 <= raw <= 0x9F:
						codes.add(normalized_for_c550(raw))
				add(off + 2)
				continue
			if hi == 1:
				if off + 1 < len(data):
					add(data[off + 1])
				add(off + 2)
				continue
			if hi == 2:
				for i in range(8):
					if off + 1 + i < len(data):
						raw = data[off + 1 + i]
						if 0x90 <= raw <= 0x9F:
							codes.add(normalized_for_c550(raw))
				add(off + 9)
				continue
			add(off + 1)
			continue
		if op < 0x90:
			if lo == 0:
				add(off + 2)
			elif lo == 1:
				add(off + 3)
			else:
				add(off + 1)
			continue
		if op < 0xF0:
			add(off + 3 + lo)
			continue
		if op == 0xF0 or op == 0xF1:
			add(off + 1)
			continue
		if op == 0xF2:
			if off + 3 < len(data):
				add(data[off + 3])
			add(off + 4)
			continue
		if op == 0xF3:
			add(off + 2)
			continue
		if op == 0xF4:
			if off + 1 < len(data):
				add(data[off + 1])
			add(off + 2)
			continue
		add(off + 1)
	return codes


def proven_codes(bank: bytes) -> dict[int, list[int]]:
	out: dict[int, list[int]] = {}
	streams = scheduler_streams_by_match(bank)
	for matchup, ptrs in streams.items():
		codes = set(COMMON_CODES)
		for ptr in ptrs:
			codes.update(walk_stream(bank, ptr))
		out[matchup] = sorted(codes)
	return out


def c_array_u16(name: str, values: list[int]) -> str:
	lines = [f"static const u16 {name}[64] PROGMEM =", "{"]
	for i in range(0, len(values), 8):
		chunk = values[i:i + 8]
		comma = "," if i + 8 < len(values) else ""
		lines.append("\t" + ",".join(f"0x{v:04X}" for v in chunk) + comma)
	lines.append("};")
	return "\n".join(lines)


def c_array_u8(name: str, values: bytes) -> str:
	lines = [f"static const u8 {name}[] PROGMEM =", "{"]
	for i in range(0, len(values), 16):
		chunk = values[i:i + 16]
		comma = "," if i + 16 < len(values) else ""
		lines.append("\t" + ",".join(f"0x{b:02X}" for b in chunk) + comma)
	lines.append("};")
	return "\n".join(lines)


def code_list(codes: list[int]) -> str:
	return ",".join(f"0x{v:02X}" for v in codes)


def emit_header() -> str:
	return '''#pragma once

#include <uzebox.h>
#include "PunchOutFrameCommandVM.h"

#define PO_BANK3_FRAMECMD_MAX_TRIGGER_STEPS 16
#define PO_BANK3_FRAMECMD_STATUS_NONE       0
#define PO_BANK3_FRAMECMD_STATUS_PROVEN     1
#define PO_BANK3_FRAMECMD_STATUS_UNPROVEN   2
#define PO_BANK3_FRAMECMD_STATUS_MISSING    3

u8 PO_Bank3FrameCommandsHasData(u8 body_bank, u8 matchup);
u8 PO_Bank3FrameCommandsIsProvenCode(u8 matchup, u8 frame_code);
u8 PO_Bank3FrameCommandsPointerStatus(u8 matchup, u8 frame_code);
u16 PO_Bank3FrameCommandsLookupPointer(u8 matchup, u8 frame_code);
u8 PO_Bank3FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
u8 PO_Bank3FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size);
u8 PO_Bank3FrameCommandsRunTrigger(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
'''


def emit_source(bank: bytes, tables: dict[str, list[int]], streams: list[int], codes: dict[int, list[int]]) -> str:
	parts: list[str] = []
	parts.append('#include <avr/pgmspace.h>')
	parts.append('#include <string.h>')
	parts.append('#include "PunchOutBank3FrameCommands.h"')
	parts.append('')
	parts.append('/* Generated from local Rev-A ROM by tools/generate_bank3_framecmd_data.py. */')
	parts.append('')
	for name, _label, _matchup, _lo, _hi, _profile in MATCHES:
		parts.append(c_array_u16(f'k{name}LoFrameCmdPtrs', tables[f'{name}Lo']))
		parts.append('')
		parts.append(c_array_u16(f'k{name}HiFrameCmdPtrs', tables[f'{name}Hi']))
		parts.append('')
	for addr in streams:
		off = bank_addr(addr)
		parts.append(c_array_u8(f'kBank3FrameCmd_{addr:04X}', bank[off:off + STREAM_WINDOW]))
		parts.append('')
	for name, _label, matchup, _lo, _hi, _profile in MATCHES:
		parts.append(f'static const u8 k{name}ProvenFrameCodes[] PROGMEM =')
		parts.append('{')
		parts.append(f'\t{code_list(codes[matchup])}')
		parts.append('};')
		parts.append('')
	parts += [
		'typedef struct',
		'{',
		'\tu16 addr;',
		'\tu8 len;',
		'\tconst u8 *data;',
		'} PO_Bank3FrameCommandStream;',
		'',
		'static const PO_Bank3FrameCommandStream kBank3FrameCmdStreams[] PROGMEM =',
		'{',
	]
	for i, addr in enumerate(streams):
		comma = ',' if i + 1 < len(streams) else ''
		parts.append(f'\t{{0x{addr:04X}, {STREAM_WINDOW}, kBank3FrameCmd_{addr:04X}}}{comma}')
	parts += [
		'};',
		'',
		'static const u16 *GetTable(u8 matchup, u8 high_table)',
		'{',
		'\tswitch(matchup)',
		'\t{',
		'\t\tcase 0x10: return high_table != 0 ? kSANDMANHiFrameCmdPtrs : kSANDMANLoFrameCmdPtrs;',
		'\t\tcase 0x20: return high_table != 0 ? kBULL2HiFrameCmdPtrs : kBULL2LoFrameCmdPtrs;',
		'\t\tcase 0x30: return high_table != 0 ? kBULL1HiFrameCmdPtrs : kBULL1LoFrameCmdPtrs;',
		'\t\tcase 0x00:',
		'\t\tdefault: return high_table != 0 ? kBULL_DEMOHiFrameCmdPtrs : kBULL_DEMOLoFrameCmdPtrs;',
		'\t}',
		'}',
		'',
		'static void WriteRam(u8 *ram, u16 ram_size, u16 addr, u8 value)',
		'{',
		'\tif(addr < ram_size)',
		'\t{',
		'\t\tram[addr] = value;',
		'\t}',
		'}',
		'',
		'static const u8 *GetProvenCodes(u8 matchup, u8 *count)',
		'{',
		'\tswitch(matchup)',
		'\t{',
		'\t\tcase 0x10:',
		'\t\t\t*count = (u8)(sizeof(kSANDMANProvenFrameCodes) / sizeof(kSANDMANProvenFrameCodes[0]));',
		'\t\t\treturn kSANDMANProvenFrameCodes;',
		'\t\tcase 0x20:',
		'\t\t\t*count = (u8)(sizeof(kBULL2ProvenFrameCodes) / sizeof(kBULL2ProvenFrameCodes[0]));',
		'\t\t\treturn kBULL2ProvenFrameCodes;',
		'\t\tcase 0x30:',
		'\t\t\t*count = (u8)(sizeof(kBULL1ProvenFrameCodes) / sizeof(kBULL1ProvenFrameCodes[0]));',
		'\t\t\treturn kBULL1ProvenFrameCodes;',
		'\t\tcase 0x00:',
		'\t\tdefault:',
		'\t\t\t*count = (u8)(sizeof(kBULL_DEMOProvenFrameCodes) / sizeof(kBULL_DEMOProvenFrameCodes[0]));',
		'\t\t\treturn kBULL_DEMOProvenFrameCodes;',
		'\t}',
		'}',
		'',
		'u8 PO_Bank3FrameCommandsHasData(u8 body_bank, u8 matchup)',
		'{',
		'\tif(body_bank != 0x03)',
		'\t{',
		'\t\treturn 0;',
		'\t}',
		'\treturn matchup == 0x00 || matchup == 0x10 || matchup == 0x20 || matchup == 0x30 ? 1 : 0;',
		'}',
		'',
		'u8 PO_Bank3FrameCommandsIsProvenCode(u8 matchup, u8 frame_code)',
		'{',
		'\tconst u8 *list;',
		'\tu8 count;',
		'\tu8 i;',
		'',
		'\tlist = GetProvenCodes(matchup, &count);',
		'\tfor(i = 0; i < count; i++)',
		'\t{',
		'\t\tif(pgm_read_byte(&list[i]) == frame_code)',
		'\t\t{',
		'\t\t\treturn 1;',
		'\t\t}',
		'\t}',
		'\treturn 0;',
		'}',
		'',
		'u16 PO_Bank3FrameCommandsLookupPointer(u8 matchup, u8 frame_code)',
		'{',
		'\tconst u16 *table;',
		'',
		'\tif(frame_code == 0)',
		'\t{',
		'\t\treturn 0;',
		'\t}',
		'\ttable = GetTable(matchup, (frame_code & 0x40) != 0 ? 1 : 0);',
		'\treturn pgm_read_word(&table[frame_code & 0x3F]);',
		'}',
		'',
		'static u8 ResolveStream(u16 addr, const u8 **data, u8 *len)',
		'{',
		'\tu8 i;',
		'',
		'\tfor(i = 0; i < (u8)(sizeof(kBank3FrameCmdStreams) / sizeof(kBank3FrameCmdStreams[0])); i++)',
		'\t{',
		'\t\tPO_Bank3FrameCommandStream row;',
		'\t\tmemcpy_P(&row, &kBank3FrameCmdStreams[i], sizeof(row));',
		'\t\tif(row.addr == addr)',
		'\t\t{',
		'\t\t\t*data = row.data;',
		'\t\t\t*len = row.len;',
		'\t\t\treturn 1;',
		'\t\t}',
		'\t}',
		'\treturn 0;',
		'}',
		'',
		'u8 PO_Bank3FrameCommandsPointerStatus(u8 matchup, u8 frame_code)',
		'{',
		'\tu16 ptr;',
		'\tconst u8 *data;',
		'\tu8 len;',
		'',
		'\tif(frame_code == 0)',
		'\t{',
		'\t\treturn PO_BANK3_FRAMECMD_STATUS_NONE;',
		'\t}',
		'\tptr = PO_Bank3FrameCommandsLookupPointer(matchup, frame_code);',
		'\tif(PO_Bank3FrameCommandsIsProvenCode(matchup, frame_code) == 0)',
		'\t{',
		'\t\treturn PO_BANK3_FRAMECMD_STATUS_UNPROVEN;',
		'\t}',
		'\tif(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)',
		'\t{',
		'\t\treturn PO_BANK3_FRAMECMD_STATUS_MISSING;',
		'\t}',
		'\treturn PO_BANK3_FRAMECMD_STATUS_PROVEN;',
		'}',
		'',
		'u8 PO_Bank3FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)',
		'{',
		'\tu16 ptr;',
		'\tconst u8 *data;',
		'\tu8 len;',
		'',
		'\tptr = PO_Bank3FrameCommandsLookupPointer(matchup, frame_code);',
		'\tif(PO_Bank3FrameCommandsIsProvenCode(matchup, frame_code) == 0)',
		'\t{',
		'\t\tPO_FrameCommandVM_MarkUnproven(vm, frame_code, ptr);',
		'\t\treturn 0;',
		'\t}',
		'\tif(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)',
		'\t{',
		'\t\tPO_FrameCommandVM_MarkMissing(vm, ptr);',
		'\t\treturn 0;',
		'\t}',
		'\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_94, (u8)(ptr & 0xFF));',
		'\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_95, (u8)(ptr >> 8));',
		'\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_93, 0x00);',
		'\tPO_FrameCommandVM_LoadStreamAddress(vm, data, len, 0, ptr);',
		'\treturn 1;',
		'}',
		'',
		'u8 PO_Bank3FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size)',
		'{',
		'\tconst u8 *data;',
		'\tu8 len;',
		'',
		'\t(void)matchup;',
		'\tif(vm->pending_stream_change == 0)',
		'\t{',
		'\t\treturn 0;',
		'\t}',
		'\tif(ResolveStream(vm->pending_stream_addr, &data, &len) == 0)',
		'\t{',
		'\t\tPO_FrameCommandVM_MarkMissing(vm, vm->pending_stream_addr);',
		'\t\treturn 0;',
		'\t}',
		'\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_94, (u8)(vm->pending_stream_addr & 0xFF));',
		'\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_95, (u8)(vm->pending_stream_addr >> 8));',
		'\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_93, vm->pending_pc);',
		'\tPO_FrameCommandVM_LoadStreamAddress(vm, data, len, vm->pending_pc, vm->pending_stream_addr);',
		'\tvm->pending_stream_change = 0;',
		'\treturn 1;',
		'}',
		'',
		'u8 PO_Bank3FrameCommandsRunTrigger(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)',
		'{',
		'\tu8 i;',
		'\tu8 result;',
		'',
		'\tif(vm->active == 0)',
		'\t{',
		'\t\tPO_Bank3FrameCommandsLoadForFrameCode(vm, matchup, frame_code, ram, ram_size);',
		'\t}',
		'\tresult = PO_FRAMECMD_RESULT_IDLE;',
		'\tfor(i = 0; i < PO_BANK3_FRAMECMD_MAX_TRIGGER_STEPS; i++)',
		'\t{',
		'\t\tif(vm->active == 0)',
		'\t\t{',
		'\t\t\tbreak;',
		'\t\t}',
		'\t\tresult = PO_FrameCommandVM_Frame(vm, ram, ram_size);',
		'\t\tPO_Bank3FrameCommandsResolvePending(vm, matchup, ram, ram_size);',
		'\t\tif(result != PO_FRAMECMD_RESULT_COMMAND && result != PO_FRAMECMD_RESULT_BRANCH)',
		'\t\t{',
		'\t\t\tbreak;',
		'\t\t}',
		'\t}',
		'\treturn result;',
		'}',
	]
	return "\n".join(parts) + "\n"


def emit_doc(bank: bytes, codes: dict[int, list[int]], proven_rows: list[tuple[str, int, int, int, int, str]], streams: list[int], audit: list[tuple[str, int, int, int, str]]) -> str:
	lines = ["# Bank-3 frame-command bindings, v33", "", "Generated by `tools/generate_bank3_framecmd_data.py` from the local Rev-A ROM.", ""]
	lines.append("The runtime binding is conservative. It only loads `$C550` streams for common control codes plus normalized `$B196` frame-code emissions observed from bank-3 scheduler streams.")
	lines.append("")
	lines.append("## Proven runtime frame codes")
	lines.append("")
	for _name, label, matchup, _lo, _hi, _profile in MATCHES:
		lines.append(f"- {label}: " + " ".join(f"${c:02X}" for c in codes[matchup]))
	lines.append("")
	lines.append("## Bound stream pointers")
	lines.append("")
	lines.append("```text")
	for ptr in streams:
		preview = " ".join(f"{bank[bank_addr(ptr) + i]:02X}" for i in range(16))
		lines.append(f"${ptr:04X}: {preview}")
	lines.append("```")
	lines.append("")
	lines.append("## Proven binding rows")
	lines.append("")
	lines.append("```text")
	for label, code, table, index, ptr, status in proven_rows:
		lines.append(f"{label:16s} code=${code:02X} table=${table:04X} index=${index:02X} ptr=${ptr:04X} {status}")
	lines.append("```")
	lines.append("")
	lines.append("## Audit summary")
	lines.append("")
	counts: dict[str, int] = {}
	for _label, _code, _ptr, _index, status in audit:
		counts[status] = counts.get(status, 0) + 1
	for key in sorted(counts):
		lines.append(f"- {key}: {counts[key]}")
	lines.append("")
	return "\n".join(lines)


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument("rom", type=Path)
	ap.add_argument("--src", type=Path, default=Path("src/PunchOutBank3FrameCommands.c"))
	ap.add_argument("--hdr", type=Path, default=Path("src/PunchOutBank3FrameCommands.h"))
	ap.add_argument("--doc", type=Path, default=Path("docs/bank3_frame_command_bindings.md"))
	ap.add_argument("--audit", type=Path, default=Path("docs/bank3_frame_command_table_audit.csv"))
	ap.add_argument("--emissions", type=Path, default=Path("docs/bank3_b196_frame_code_emissions.csv"))
	args = ap.parse_args()

	prg = read_prg(args.rom)
	bank = prg[BANK_ID * 0x2000:(BANK_ID + 1) * 0x2000]
	codes = proven_codes(bank)
	tables: dict[str, list[int]] = {}
	unique: set[int] = set()
	proven_rows: list[tuple[str, int, int, int, int, str]] = []
	audit: list[tuple[str, int, int, int, str]] = []
	emission_rows: list[tuple[str, str, str]] = []
	streams_by_match = scheduler_streams_by_match(bank)
	for name, label, matchup, lo_table, hi_table, _profile in MATCHES:
		tables[f"{name}Lo"] = ptr_table(bank, lo_table)
		tables[f"{name}Hi"] = ptr_table(bank, hi_table)
		for ptr in streams_by_match[matchup]:
			for code in sorted(walk_stream(bank, ptr)):
				emission_rows.append((label, f"{ptr:04X}", f"{code:02X}"))
		for code in codes[matchup]:
			ptr = table_ptr_for_code(bank, lo_table, hi_table, code)
			status = "bound" if plausible_stream_ptr(ptr) else "missing"
			if plausible_stream_ptr(ptr):
				unique.add(ptr)
			proven_rows.append((label, code, hi_table if code >= 0x40 else lo_table, code & 0x3F, ptr, status))
		for code in range(0x80):
			ptr = table_ptr_for_code(bank, lo_table, hi_table, code)
			if code in codes[matchup]:
				status = "proven" if plausible_stream_ptr(ptr) else "proven_missing"
			elif plausible_stream_ptr(ptr):
				status = "plausible_unproven"
			else:
				status = "invalid_ptr"
			audit.append((label, code, ptr, code & 0x3F, status))

	streams = sorted(unique)
	args.hdr.write_text(emit_header())
	args.src.write_text(emit_source(bank, tables, streams, codes))
	args.doc.write_text(emit_doc(bank, codes, proven_rows, streams, audit))
	with args.audit.open("w", newline="") as f:
		w = csv.writer(f)
		w.writerow(["opponent", "frame_code", "table_index", "ptr", "status"])
		for label, code, ptr, index, status in audit:
			w.writerow([label, f"{code:02X}", f"{index:02X}", f"{ptr:04X}", status])
	with args.emissions.open("w", newline="") as f:
		w = csv.writer(f)
		w.writerow(["opponent", "stream", "normalized_c550_code"])
		w.writerows(sorted(set(emission_rows)))


if __name__ == "__main__":
	main()
