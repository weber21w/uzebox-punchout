#!/usr/bin/env python3
"""Generate bank-2 C550 frame-command bindings from a Rev-A ROM.

This mirrors the conservative bank-0 frame-command binding, but uses the
bank-2 opponent header ptr1/ptr2 tables for Von Kaiser and Great Tiger.
The proven frame-code set is intentionally narrow: common contact codes plus
codes observed from bank-2 $B196 streams after $C4E7 normalizes bit7.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

BANK_ID = 2
MATCHES = [
	("KAISER", "Von Kaiser", 0x00, 0x89CD, 0x8A01),
	("TIGER", "Great Tiger", 0x10, 0x8A05, 0x8A39),
]

PROVEN_CODES: dict[int, list[int]] = {
	0x00: [0x01, 0x02, 0x10, 0x16, 0x17, 0x40, 0x41],
	0x10: [0x01, 0x02, 0x10, 0x16, 0x17, 0x18, 0x19, 0x40, 0x41],
}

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
		raise ValueError(f"bank-2 address out of range: ${addr:04X}")
	return addr - 0x8000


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


def code_list(matchup: int) -> str:
	return ",".join(f"0x{v:02X}" for v in PROVEN_CODES[matchup])


def emit_header() -> str:
	return '''#pragma once

#include <uzebox.h>
#include "PunchOutFrameCommandVM.h"

#define PO_BANK2_FRAMECMD_MAX_TRIGGER_STEPS 16
#define PO_BANK2_FRAMECMD_STATUS_NONE       0
#define PO_BANK2_FRAMECMD_STATUS_PROVEN     1
#define PO_BANK2_FRAMECMD_STATUS_UNPROVEN   2
#define PO_BANK2_FRAMECMD_STATUS_MISSING    3

u8 PO_Bank2FrameCommandsHasData(u8 body_bank, u8 matchup);
u8 PO_Bank2FrameCommandsIsProvenCode(u8 matchup, u8 frame_code);
u8 PO_Bank2FrameCommandsPointerStatus(u8 matchup, u8 frame_code);
u16 PO_Bank2FrameCommandsLookupPointer(u8 matchup, u8 frame_code);
u8 PO_Bank2FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
u8 PO_Bank2FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size);
u8 PO_Bank2FrameCommandsRunTrigger(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
'''


def emit_source(bank: bytes, tables: dict[str, list[int]], streams: list[int]) -> str:
	parts: list[str] = []
	parts.append('#include <avr/pgmspace.h>')
	parts.append('#include <string.h>')
	parts.append('#include "PunchOutBank2FrameCommands.h"')
	parts.append('')
	parts.append('/*')
	parts.append(' * Generated from local Rev-A ROM by tools/generate_bank2_framecmd_data.py.')
	parts.append(' *')
	parts.append(' * v27 adds conservative $C550 frame-command bindings for bank 2.')
	parts.append(' * Proven codes come from common contact/frame-path entries plus bank-2')
	parts.append(' * $B196 stream emissions after $C4E7 clears bit7.')
	parts.append(' */')
	parts.append('')
	for key in ['KAISERLo', 'KAISERHi', 'TIGERLo', 'TIGERHi']:
		parts.append(c_array_u16(f'k{key}FrameCmdPtrs', tables[key]))
		parts.append('')
	for addr in streams:
		off = bank_addr(addr)
		parts.append(c_array_u8(f'kBank2FrameCmd_{addr:04X}', bank[off:off + STREAM_WINDOW]))
		parts.append('')
	for name, _label, matchup, _lo, _hi in MATCHES:
		parts.append(f'static const u8 k{name}ProvenFrameCodes[] PROGMEM =')
		parts.append('{')
		parts.append(f'\t{code_list(matchup)}')
		parts.append('};')
		parts.append('')
	parts += [
		'typedef struct',
		'{',
		'\tu16 addr;',
		'\tu8 len;',
		'\tconst u8 *data;',
		'} PO_Bank2FrameCommandStream;',
		'',
		'static const PO_Bank2FrameCommandStream kBank2FrameCmdStreams[] PROGMEM =',
		'{',
	]
	for i, addr in enumerate(streams):
		comma = ',' if i + 1 < len(streams) else ''
		parts.append(f'\t{{0x{addr:04X}, {STREAM_WINDOW}, kBank2FrameCmd_{addr:04X}}}{comma}')
	parts += [
		'};',
		'',
		'static const u16 *GetTable(u8 matchup, u8 high_table)',
		'{',
		'\tif(matchup == 0x10)',
		'\t{',
		'\t\treturn high_table != 0 ? kTIGERHiFrameCmdPtrs : kTIGERLoFrameCmdPtrs;',
		'\t}',
		'\treturn high_table != 0 ? kKAISERHiFrameCmdPtrs : kKAISERLoFrameCmdPtrs;',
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
		'\tif(matchup == 0x10)',
		'\t{',
		'\t\t*count = (u8)(sizeof(kTIGERProvenFrameCodes) / sizeof(kTIGERProvenFrameCodes[0]));',
		'\t\treturn kTIGERProvenFrameCodes;',
		'\t}',
		'\t*count = (u8)(sizeof(kKAISERProvenFrameCodes) / sizeof(kKAISERProvenFrameCodes[0]));',
		'\treturn kKAISERProvenFrameCodes;',
		'}',
		'',
		'u8 PO_Bank2FrameCommandsHasData(u8 body_bank, u8 matchup)',
		'{',
		'\tif(body_bank != 0x02)',
		'\t{',
		'\t\treturn 0;',
		'\t}',
		'\treturn matchup == 0x00 || matchup == 0x10 ? 1 : 0;',
		'}',
		'',
		'u8 PO_Bank2FrameCommandsIsProvenCode(u8 matchup, u8 frame_code)',
		'{',
		'\tconst u8 *codes;',
		'\tu8 count;',
		'\tu8 i;',
		'',
		'\tcodes = GetProvenCodes(matchup, &count);',
		'\tfor(i = 0; i < count; i++)',
		'\t{',
		'\t\tif(pgm_read_byte(&codes[i]) == frame_code)',
		'\t\t{',
		'\t\t\treturn 1;',
		'\t\t}',
		'\t}',
		'\treturn 0;',
		'}',
		'',
		'u16 PO_Bank2FrameCommandsLookupPointer(u8 matchup, u8 frame_code)',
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
		'\tfor(i = 0; i < (u8)(sizeof(kBank2FrameCmdStreams) / sizeof(kBank2FrameCmdStreams[0])); i++)',
		'\t{',
		'\t\tPO_Bank2FrameCommandStream row;',
		'\t\tmemcpy_P(&row, &kBank2FrameCmdStreams[i], sizeof(row));',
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
		'u8 PO_Bank2FrameCommandsPointerStatus(u8 matchup, u8 frame_code)',
		'{',
		'\tu16 ptr;',
		'\tconst u8 *data;',
		'\tu8 len;',
		'',
		'\tif(frame_code == 0)',
		'\t{',
		'\t\treturn PO_BANK2_FRAMECMD_STATUS_NONE;',
		'\t}',
		'\tptr = PO_Bank2FrameCommandsLookupPointer(matchup, frame_code);',
		'\tif(PO_Bank2FrameCommandsIsProvenCode(matchup, frame_code) == 0)',
		'\t{',
		'\t\treturn PO_BANK2_FRAMECMD_STATUS_UNPROVEN;',
		'\t}',
		'\tif(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)',
		'\t{',
		'\t\treturn PO_BANK2_FRAMECMD_STATUS_MISSING;',
		'\t}',
		'\treturn PO_BANK2_FRAMECMD_STATUS_PROVEN;',
		'}',
		'',
		'u8 PO_Bank2FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)',
		'{',
		'\tu16 ptr;',
		'\tconst u8 *data;',
		'\tu8 len;',
		'',
		'\tptr = PO_Bank2FrameCommandsLookupPointer(matchup, frame_code);',
		'\tif(PO_Bank2FrameCommandsIsProvenCode(matchup, frame_code) == 0)',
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
		'u8 PO_Bank2FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size)',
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
		'u8 PO_Bank2FrameCommandsRunTrigger(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)',
		'{',
		'\tu8 i;',
		'\tu8 result;',
		'',
		'\tif(vm->active == 0)',
		'\t{',
		'\t\tPO_Bank2FrameCommandsLoadForFrameCode(vm, matchup, frame_code, ram, ram_size);',
		'\t}',
		'\tresult = PO_FRAMECMD_RESULT_IDLE;',
		'\tfor(i = 0; i < PO_BANK2_FRAMECMD_MAX_TRIGGER_STEPS; i++)',
		'\t{',
		'\t\tif(vm->active == 0)',
		'\t\t{',
		'\t\t\tbreak;',
		'\t\t}',
		'\t\tresult = PO_FrameCommandVM_Frame(vm, ram, ram_size);',
		'\t\tPO_Bank2FrameCommandsResolvePending(vm, matchup, ram, ram_size);',
		'\t\tif(result != PO_FRAMECMD_RESULT_COMMAND && result != PO_FRAMECMD_RESULT_BRANCH)',
		'\t\t{',
		'\t\t\tbreak;',
		'\t\t}',
		'\t}',
		'\treturn result;',
		'}',
	]
	return "\n".join(parts) + "\n"


def emit_doc(bank: bytes, proven_rows: list[tuple[str, str, int, int, int, int, str]], streams: list[int], audit: list[tuple[str, int, int, int, str]]) -> str:
	lines = ["# Bank-2 frame-command bindings, v27", "", "Generated by `tools/generate_bank2_framecmd_data.py` from the local Rev-A ROM.", ""]
	lines.append("The runtime binding is conservative. It only loads `$C550` streams for common contact codes plus `$B196` frame-code emissions observed from bank-2 streams after `$C4E7` normalizes bit 7.")
	lines.append("")
	lines.append("## Proven runtime frame codes")
	lines.append("")
	for name, label, matchup, _lo, _hi in MATCHES:
		codes = " ".join(f"${c:02X}" for c in PROVEN_CODES[matchup])
		lines.append(f"- {label}: {codes}")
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
	for name, label, code, table, index, ptr, status in proven_rows:
		lines.append(f"{label:12s} code=${code:02X} table=${table:04X} index=${index:02X} ptr=${ptr:04X} {status}")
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
	ap.add_argument("--src", type=Path, default=Path("src/PunchOutBank2FrameCommands.c"))
	ap.add_argument("--hdr", type=Path, default=Path("src/PunchOutBank2FrameCommands.h"))
	ap.add_argument("--doc", type=Path, default=Path("docs/bank2_frame_command_bindings.md"))
	ap.add_argument("--audit", type=Path, default=Path("docs/bank2_frame_command_table_audit.csv"))
	args = ap.parse_args()

	prg = read_prg(args.rom)
	bank = prg[BANK_ID * 0x2000:(BANK_ID + 1) * 0x2000]

	tables: dict[str, list[int]] = {}
	unique: set[int] = set()
	proven_rows: list[tuple[str, str, int, int, int, int, str]] = []
	audit: list[tuple[str, int, int, int, str]] = []
	for name, label, matchup, lo_table, hi_table in MATCHES:
		tables[f"{name}Lo"] = ptr_table(bank, lo_table)
		tables[f"{name}Hi"] = ptr_table(bank, hi_table)
		for code in PROVEN_CODES[matchup]:
			ptr = table_ptr_for_code(bank, lo_table, hi_table, code)
			status = "bound" if plausible_stream_ptr(ptr) else "missing"
			if plausible_stream_ptr(ptr):
				unique.add(ptr)
			proven_rows.append((name, label, code, hi_table if code >= 0x40 else lo_table, code & 0x3F, ptr, status))
		for code in range(0x80):
			ptr = table_ptr_for_code(bank, lo_table, hi_table, code)
			if code in PROVEN_CODES[matchup]:
				status = "proven" if plausible_stream_ptr(ptr) else "proven_missing"
			elif plausible_stream_ptr(ptr):
				status = "plausible_unproven"
			else:
				status = "invalid_ptr"
			audit.append((label, code, ptr, code & 0x3F, status))

	streams = sorted(unique)
	args.hdr.write_text(emit_header())
	args.src.write_text(emit_source(bank, tables, streams))
	args.doc.write_text(emit_doc(bank, proven_rows, streams, audit))
	with args.audit.open("w", newline="") as f:
		w = csv.writer(f)
		w.writerow(["opponent", "frame_code", "table_index", "ptr", "status"])
		for label, code, ptr, index, status in audit:
			w.writerow([label, f"{code:02X}", f"{index:02X}", f"{ptr:04X}", status])


if __name__ == "__main__":
	main()
