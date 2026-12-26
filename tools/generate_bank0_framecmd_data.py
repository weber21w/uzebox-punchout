#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

MATCHES = [
	('GLASS', 0x00, 0x8AEF, 0x8B23),
	('DON1', 0x10, 0x8B27, 0x8B5B),
	('DON2', 0x20, 0x8B27, 0x8B5B),
]

# v16: bind only codes proven by either the frame-path/contact traces or
# the bank-0 $B196 streams after $C4E7 clears bit7.  The pattern streams
# emit visual codes like $95-$99, but $C4E7 first rewrites them to $15-$19
# before the $C550 dispatcher is allowed to run.
PROVEN_CODES: dict[int, list[int]] = {
	0x00: [0x01, 0x02, 0x10, 0x15, 0x16, 0x19, 0x40, 0x41],
	0x10: [0x01, 0x02, 0x10, 0x15, 0x16, 0x17, 0x18, 0x19, 0x40, 0x41],
	0x20: [0x01, 0x02, 0x10, 0x15, 0x16, 0x17, 0x18, 0x19, 0x40, 0x41],
}

WINDOW = 96
TABLE_COUNT = 64


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if len(data) < 16 or data[:4] != b'NES\x1a':
		raise SystemExit('ERROR: not an iNES ROM')
	trainer = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 16 * 1024
	return data[16 + trainer:16 + trainer + prg_size]


def bank0_addr(prg: bytes, addr: int) -> int:
	if not (0x8000 <= addr <= 0x9FFF):
		raise ValueError(f'bank-0 address out of range: ${addr:04X}')
	return addr - 0x8000


def ptr_table(prg: bytes, addr: int) -> list[int]:
	base = bank0_addr(prg, addr)
	out: list[int] = []
	for i in range(TABLE_COUNT):
		p = base + i * 2
		lo = prg[p]
		hi = prg[p + 1]
		out.append(lo | (hi << 8))
	return out


def table_ptr_for_code(prg: bytes, lo_table: int, hi_table: int, frame_code: int) -> int:
	table = hi_table if frame_code >= 0x40 else lo_table
	index = frame_code & 0x3F
	base = bank0_addr(prg, table) + index * 2
	return prg[base] | (prg[base + 1] << 8)


def plausible_stream_ptr(v: int) -> bool:
	return 0x8000 <= v <= 0x9FFF


def c_array_u8(name: str, values: bytes) -> str:
	lines = [f'static const u8 {name}[] PROGMEM =']
	lines.append('{')
	for i in range(0, len(values), 16):
		chunk = values[i:i + 16]
		comma = ',' if i + 16 < len(values) else ''
		lines.append('\t' + ','.join(f'0x{b:02X}' for b in chunk) + comma)
	lines.append('};')
	return '\n'.join(lines)


def c_array_u16(name: str, values: list[int]) -> str:
	lines = [f'static const u16 {name}[64] PROGMEM =']
	lines.append('{')
	for i in range(0, len(values), 8):
		chunk = values[i:i + 8]
		comma = ',' if i + 8 < len(values) else ''
		lines.append('\t' + ','.join(f'0x{v:04X}' for v in chunk) + comma)
	lines.append('};')
	return '\n'.join(lines)


def c_code_list(matchup: int) -> str:
	return ','.join(f'0x{v:02X}' for v in PROVEN_CODES[matchup])


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument('rom', type=Path)
	ap.add_argument('--src', type=Path, default=Path('src/PunchOutBank0FrameCommands.c'))
	ap.add_argument('--hdr', type=Path, default=Path('src/PunchOutBank0FrameCommands.h'))
	ap.add_argument('--doc', type=Path, default=Path('docs/bank0_frame_command_streams.md'))
	args = ap.parse_args()

	prg = read_prg(args.rom)
	bank0 = prg[:0x2000]

	all_tables: dict[str, list[int]] = {}
	unique: set[int] = set()
	proven_rows: list[tuple[str, int, int, int, int, int]] = []
	for name, matchup, p1, p2 in MATCHES:
		for suffix, ptr in [('Lo', p1), ('Hi', p2)]:
			arr = ptr_table(bank0, ptr)
			all_tables[f'{name}{suffix}'] = arr
		for code in PROVEN_CODES[matchup]:
			ptr = table_ptr_for_code(bank0, p1, p2, code)
			if plausible_stream_ptr(ptr):
				unique.add(ptr)
			proven_rows.append((name, matchup, code, p2 if code >= 0x40 else p1, code & 0x3F, ptr))

	unique_list = sorted(unique)

	h = '''#pragma once

#include <uzebox.h>
#include "PunchOutFrameCommandVM.h"

#define PO_BANK0_FRAMECMD_MAX_TRIGGER_STEPS 16
#define PO_BANK0_FRAMECMD_STATUS_NONE       0
#define PO_BANK0_FRAMECMD_STATUS_PROVEN     1
#define PO_BANK0_FRAMECMD_STATUS_UNPROVEN   2
#define PO_BANK0_FRAMECMD_STATUS_MISSING    3

u8 PO_Bank0FrameCommandsHasData(u8 matchup);
u8 PO_Bank0FrameCommandsIsProvenCode(u8 matchup, u8 frame_code);
u8 PO_Bank0FrameCommandsPointerStatus(u8 matchup, u8 frame_code);
u16 PO_Bank0FrameCommandsLookupPointer(u8 matchup, u8 frame_code);
u8 PO_Bank0FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
u8 PO_Bank0FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size);
u8 PO_Bank0FrameCommandsRunTrigger(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
'''
	args.hdr.write_text(h)

	parts: list[str] = []
	parts.append('#include <avr/pgmspace.h>')
	parts.append('#include <string.h>')
	parts.append('#include "PunchOutBank0FrameCommands.h"')
	parts.append('')
	parts.append('/*')
	parts.append(' * Generated from local Rev-A ROM by tools/generate_bank0_framecmd_data.py.')
	parts.append(' *')
	parts.append(' * v16 keeps the raw 64-entry pointer tables for inspection, but only')
	parts.append(' * binds frame-command streams for codes proven by frame/contact traces.')
	parts.append(' * $B196 emits $95-$99, but $C4E7 clears bit7 before $C550 runs.')
	parts.append(' */')
	parts.append('')
	for key in ['GLASSLo','GLASSHi','DON1Lo','DON1Hi','DON2Lo','DON2Hi']:
		parts.append(c_array_u16(f'k{key}FrameCmdPtrs', all_tables[key]))
		parts.append('')
	for addr in unique_list:
		off = bank0_addr(bank0, addr)
		parts.append(c_array_u8(f'kFrameCmd_{addr:04X}', bank0[off:off + WINDOW]))
		parts.append('')
	for name, matchup, p1, p2 in MATCHES:
		parts.append(f'static const u8 k{name}ProvenFrameCodes[] PROGMEM =')
		parts.append('{')
		parts.append(f'\t{c_code_list(matchup)}')
		parts.append('};')
		parts.append('')
	parts.append('typedef struct')
	parts.append('{')
	parts.append('\tu16 addr;')
	parts.append('\tu8 len;')
	parts.append('\tconst u8 *data;')
	parts.append('} PO_Bank0FrameCommandStream;')
	parts.append('')
	parts.append('static const PO_Bank0FrameCommandStream kFrameCmdStreams[] PROGMEM =')
	parts.append('{')
	for i, addr in enumerate(unique_list):
		comma = ',' if i + 1 < len(unique_list) else ''
		parts.append(f'\t{{0x{addr:04X}, {WINDOW}, kFrameCmd_{addr:04X}}}{comma}')
	parts.append('};')
	parts.append('')
	parts.append('static const u16 *GetTable(u8 matchup, u8 high_table)')
	parts.append('{')
	parts.append('\tif(matchup == 0x10)')
	parts.append('\t{')
	parts.append('\t\treturn high_table != 0 ? kDON1HiFrameCmdPtrs : kDON1LoFrameCmdPtrs;')
	parts.append('\t}')
	parts.append('\tif(matchup == 0x20)')
	parts.append('\t{')
	parts.append('\t\treturn high_table != 0 ? kDON2HiFrameCmdPtrs : kDON2LoFrameCmdPtrs;')
	parts.append('\t}')
	parts.append('\treturn high_table != 0 ? kGLASSHiFrameCmdPtrs : kGLASSLoFrameCmdPtrs;')
	parts.append('}')
	parts.append('')
	parts.append('static void WriteRam(u8 *ram, u16 ram_size, u16 addr, u8 value)')
	parts.append('{')
	parts.append('\tif(addr < ram_size)')
	parts.append('\t{')
	parts.append('\t\tram[addr] = value;')
	parts.append('\t}')
	parts.append('}')
	parts.append('')
	parts.append('static const u8 *GetProvenCodes(u8 matchup, u8 *count)')
	parts.append('{')
	parts.append('\tif(matchup == 0x10)')
	parts.append('\t{')
	parts.append('\t\t*count = (u8)(sizeof(kDON1ProvenFrameCodes) / sizeof(kDON1ProvenFrameCodes[0]));')
	parts.append('\t\treturn kDON1ProvenFrameCodes;')
	parts.append('\t}')
	parts.append('\tif(matchup == 0x20)')
	parts.append('\t{')
	parts.append('\t\t*count = (u8)(sizeof(kDON2ProvenFrameCodes) / sizeof(kDON2ProvenFrameCodes[0]));')
	parts.append('\t\treturn kDON2ProvenFrameCodes;')
	parts.append('\t}')
	parts.append('\t*count = (u8)(sizeof(kGLASSProvenFrameCodes) / sizeof(kGLASSProvenFrameCodes[0]));')
	parts.append('\treturn kGLASSProvenFrameCodes;')
	parts.append('}')
	parts.append('')
	parts.append('u8 PO_Bank0FrameCommandsHasData(u8 matchup)')
	parts.append('{')
	parts.append('\treturn matchup == 0x00 || matchup == 0x10 || matchup == 0x20 ? 1 : 0;')
	parts.append('}')
	parts.append('')
	parts.append('u8 PO_Bank0FrameCommandsIsProvenCode(u8 matchup, u8 frame_code)')
	parts.append('{')
	parts.append('\tconst u8 *codes;')
	parts.append('\tu8 count;')
	parts.append('\tu8 i;')
	parts.append('')
	parts.append('\tif(PO_Bank0FrameCommandsHasData(matchup) == 0)')
	parts.append('\t{')
	parts.append('\t\treturn 0;')
	parts.append('\t}')
	parts.append('\tcodes = GetProvenCodes(matchup, &count);')
	parts.append('\tfor(i = 0; i < count; i++)')
	parts.append('\t{')
	parts.append('\t\tif(pgm_read_byte(&codes[i]) == frame_code)')
	parts.append('\t\t{')
	parts.append('\t\t\treturn 1;')
	parts.append('\t\t}')
	parts.append('\t}')
	parts.append('\treturn 0;')
	parts.append('}')
	parts.append('')
	parts.append('u16 PO_Bank0FrameCommandsLookupPointer(u8 matchup, u8 frame_code)')
	parts.append('{')
	parts.append('\tconst u16 *table;')
	parts.append('\tu8 high_table;')
	parts.append('\tu8 index;')
	parts.append('')
	parts.append('\tif(PO_Bank0FrameCommandsHasData(matchup) == 0 || frame_code == 0)')
	parts.append('\t{')
	parts.append('\t\treturn 0;')
	parts.append('\t}')
	parts.append('')
	parts.append('\thigh_table = frame_code >= 0x40 ? 1 : 0;')
	parts.append('\tindex = (u8)(frame_code & 0x3F);')
	parts.append('\ttable = GetTable(matchup, high_table);')
	parts.append('\treturn pgm_read_word(&table[index]);')
	parts.append('}')
	parts.append('')
	parts.append('static u8 ResolveStream(u16 addr, const u8 **data, u8 *len)')
	parts.append('{')
	parts.append('\tu8 i;')
	parts.append('')
	parts.append('\tfor(i = 0; i < (u8)(sizeof(kFrameCmdStreams) / sizeof(kFrameCmdStreams[0])); i++)')
	parts.append('\t{')
	parts.append('\t\tPO_Bank0FrameCommandStream row;')
	parts.append('\t\tmemcpy_P(&row, &kFrameCmdStreams[i], sizeof(row));')
	parts.append('\t\tif(row.addr == addr)')
	parts.append('\t\t{')
	parts.append('\t\t\t*data = row.data;')
	parts.append('\t\t\t*len = row.len;')
	parts.append('\t\t\treturn 1;')
	parts.append('\t\t}')
	parts.append('\t}')
	parts.append('\treturn 0;')
	parts.append('}')
	parts.append('')
	parts.append('u8 PO_Bank0FrameCommandsPointerStatus(u8 matchup, u8 frame_code)')
	parts.append('{')
	parts.append('\tu16 ptr;')
	parts.append('\tconst u8 *data;')
	parts.append('\tu8 len;')
	parts.append('')
	parts.append('\tif(PO_Bank0FrameCommandsHasData(matchup) == 0 || frame_code == 0)')
	parts.append('\t{')
	parts.append('\t\treturn PO_BANK0_FRAMECMD_STATUS_NONE;')
	parts.append('\t}')
	parts.append('\tptr = PO_Bank0FrameCommandsLookupPointer(matchup, frame_code);')
	parts.append('\tif(PO_Bank0FrameCommandsIsProvenCode(matchup, frame_code) == 0)')
	parts.append('\t{')
	parts.append('\t\treturn PO_BANK0_FRAMECMD_STATUS_UNPROVEN;')
	parts.append('\t}')
	parts.append('\tif(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)')
	parts.append('\t{')
	parts.append('\t\treturn PO_BANK0_FRAMECMD_STATUS_MISSING;')
	parts.append('\t}')
	parts.append('\treturn PO_BANK0_FRAMECMD_STATUS_PROVEN;')
	parts.append('}')
	parts.append('')
	parts.append('u8 PO_Bank0FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)')
	parts.append('{')
	parts.append('\tu16 ptr;')
	parts.append('\tconst u8 *data;')
	parts.append('\tu8 len;')
	parts.append('')
	parts.append('\tptr = PO_Bank0FrameCommandsLookupPointer(matchup, frame_code);')
	parts.append('\tif(PO_Bank0FrameCommandsIsProvenCode(matchup, frame_code) == 0)')
	parts.append('\t{')
	parts.append('\t\tPO_FrameCommandVM_MarkUnproven(vm, frame_code, ptr);')
	parts.append('\t\treturn 0;')
	parts.append('\t}')
	parts.append('\tif(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)')
	parts.append('\t{')
	parts.append('\t\tPO_FrameCommandVM_MarkMissing(vm, ptr);')
	parts.append('\t\treturn 0;')
	parts.append('\t}')
	parts.append('\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_94, (u8)(ptr & 0xFF));')
	parts.append('\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_95, (u8)(ptr >> 8));')
	parts.append('\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_93, 0x00);')
	parts.append('\tPO_FrameCommandVM_LoadStreamAddress(vm, data, len, 0, ptr);')
	parts.append('\treturn 1;')
	parts.append('}')
	parts.append('')
	parts.append('u8 PO_Bank0FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size)')
	parts.append('{')
	parts.append('\tconst u8 *data;')
	parts.append('\tu8 len;')
	parts.append('')
	parts.append('\t(void)matchup;')
	parts.append('\tif(vm->pending_stream_change == 0)')
	parts.append('\t{')
	parts.append('\t\treturn 0;')
	parts.append('\t}')
	parts.append('\tif(ResolveStream(vm->pending_stream_addr, &data, &len) == 0)')
	parts.append('\t{')
	parts.append('\t\tPO_FrameCommandVM_MarkMissing(vm, vm->pending_stream_addr);')
	parts.append('\t\treturn 0;')
	parts.append('\t}')
	parts.append('\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_94, (u8)(vm->pending_stream_addr & 0xFF));')
	parts.append('\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_95, (u8)(vm->pending_stream_addr >> 8));')
	parts.append('\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_93, vm->pending_pc);')
	parts.append('\tPO_FrameCommandVM_LoadStreamAddress(vm, data, len, vm->pending_pc, vm->pending_stream_addr);')
	parts.append('\tvm->pending_stream_change = 0;')
	parts.append('\treturn 1;')
	parts.append('}')
	parts.append('')
	parts.append('u8 PO_Bank0FrameCommandsRunTrigger(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)')
	parts.append('{')
	parts.append('\tu8 i;')
	parts.append('\tu8 result;')
	parts.append('')
	parts.append('\tif(vm->active == 0)')
	parts.append('\t{')
	parts.append('\t\tPO_Bank0FrameCommandsLoadForFrameCode(vm, matchup, frame_code, ram, ram_size);')
	parts.append('\t}')
	parts.append('\tresult = PO_FRAMECMD_RESULT_IDLE;')
	parts.append('\tfor(i = 0; i < PO_BANK0_FRAMECMD_MAX_TRIGGER_STEPS; i++)')
	parts.append('\t{')
	parts.append('\t\tif(vm->active == 0)')
	parts.append('\t\t{')
	parts.append('\t\t\tbreak;')
	parts.append('\t\t}')
	parts.append('\t\tresult = PO_FrameCommandVM_Frame(vm, ram, ram_size);')
	parts.append('\t\tPO_Bank0FrameCommandsResolvePending(vm, matchup, ram, ram_size);')
	parts.append('\t\tif(result != PO_FRAMECMD_RESULT_COMMAND && result != PO_FRAMECMD_RESULT_BRANCH)')
	parts.append('\t\t{')
	parts.append('\t\t\tbreak;')
	parts.append('\t\t}')
	parts.append('\t}')
	parts.append('\treturn result;')
	parts.append('}')
	parts.append('')
	args.src.write_text('\n'.join(parts))

	md: list[str] = []
	md.append('# Bank-0 `$C550` frame-command streams')
	md.append('')
	md.append('Generated from the local Rev-A ROM by `tools/generate_bank0_framecmd_data.py`.')
	md.append('')
	md.append('v16 keeps the raw 64-entry pointer tables for inspection, but only emits')
	md.append('runtime byte streams for codes proven by frame/contact traces or by')
	md.append('normalized bank-0 $B196 emissions.')
	md.append('')
	md.append('Important: $B196 emits visual codes such as $95-$99. $C4E7 clears bit7')
	md.append('before $C550 dispatch, so those emissions prove $15-$19 bindings.')
	md.append('')
	md.append('`$C4B3-$C4BD` selects a stream pointer using `$90`:')
	md.append('')
	md.append('- `$90 < $40`: use opponent record `ptr1`.')
	md.append('- `$90 >= $40`: subtract `$40` and use opponent record `ptr2`.')
	md.append('- selected pointer is written to `$94/$95`; `$93` is the byte index consumed by `$C550`.')
	md.append('')
	md.append('## Pointer table anchors')
	md.append('')
	md.append('| matchup | low table | high table | proven frame codes |')
	md.append('|---:|---:|---:|---|')
	for name, matchup, p1, p2 in MATCHES:
		codes = ' '.join(f'`${v:02X}`' for v in PROVEN_CODES[matchup])
		md.append(f'| `${matchup:02X}` | `${p1:04X}` | `${p2:04X}` | {codes} |')
	md.append('')
	md.append('## Proven bindings')
	md.append('')
	md.append('| matchup | code | table | index | pointer |')
	md.append('|---:|---:|---:|---:|---:|')
	for name, matchup, code, table, index, ptr in proven_rows:
		md.append(f'| `{name}`/`${matchup:02X}` | `${code:02X}` | `${table:04X}` | `${index:02X}` | `${ptr:04X}` |')
	md.append('')
	md.append('## Runtime stream windows')
	md.append('')
	md.append('These are 96-byte windows around proven bank-local starts, not complete proof of final stream extent.')
	md.append('')
	for addr in unique_list:
		md.append(f'- `${addr:04X}`')
	args.doc.write_text('\n'.join(md) + '\n')

if __name__ == '__main__':
	main()
