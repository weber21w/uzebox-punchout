#!/usr/bin/env python3
"""Generate bank-1 / King Hippo C550 frame-command bindings from a Rev-A ROM."""
from __future__ import annotations

import argparse
from pathlib import Path

BANK_ID = 1
LO_TABLE = 0x871B
HI_TABLE = 0x8751
TABLE_COUNT = 64
STREAM_WINDOW = 96
PROVEN_CODES = [0x01, 0x02, 0x10, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x40, 0x41]


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if len(data) < 16 or data[:4] != b"NES\x1a":
		raise SystemExit("ERROR: not an iNES ROM")
	trainer = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 0x4000
	return data[16 + trainer:16 + trainer + prg_size]


def bank_addr(addr: int) -> int:
	if not (0x8000 <= addr <= 0x9FFF):
		raise ValueError(f"bank-1 address out of range: ${addr:04X}")
	return addr - 0x8000


def read_u16(bank: bytes, addr: int) -> int:
	off = bank_addr(addr)
	return bank[off] | (bank[off + 1] << 8)


def ptr_table(bank: bytes, addr: int) -> list[int]:
	return [read_u16(bank, addr + i * 2) for i in range(TABLE_COUNT)]


def lookup(lo: list[int], hi: list[int], frame_code: int) -> int:
	table = hi if frame_code >= 0x40 else lo
	return table[frame_code & 0x3F]


def c_array_u16(name: str, values: list[int]) -> str:
	lines = [f"static const u16 {name}[64] PROGMEM =", "{"]
	for i in range(0, len(values), 8):
		comma = "," if i + 8 < len(values) else ""
		lines.append("\t" + ",".join(f"0x{v:04X}" for v in values[i:i + 8]) + comma)
	lines.append("};")
	return "\n".join(lines)


def c_array_u8(name: str, values: bytes) -> str:
	lines = [f"static const u8 {name}[] PROGMEM =", "{"]
	for i in range(0, len(values), 16):
		comma = "," if i + 16 < len(values) else ""
		lines.append("\t" + ",".join(f"0x{b:02X}" for b in values[i:i + 16]) + comma)
	lines.append("};")
	return "\n".join(lines)


def emit_header() -> str:
	return '''#pragma once

#include <uzebox.h>
#include "PunchOutFrameCommandVM.h"

#define PO_BANK1_FRAMECMD_MAX_TRIGGER_STEPS 16
#define PO_BANK1_FRAMECMD_STATUS_NONE       0
#define PO_BANK1_FRAMECMD_STATUS_PROVEN     1
#define PO_BANK1_FRAMECMD_STATUS_UNPROVEN   2
#define PO_BANK1_FRAMECMD_STATUS_MISSING    3

u8 PO_Bank1FrameCommandsHasData(u8 body_bank, u8 matchup);
u8 PO_Bank1FrameCommandsIsProvenCode(u8 matchup, u8 frame_code);
u8 PO_Bank1FrameCommandsPointerStatus(u8 matchup, u8 frame_code);
u16 PO_Bank1FrameCommandsLookupPointer(u8 matchup, u8 frame_code);
u8 PO_Bank1FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
u8 PO_Bank1FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size);
u8 PO_Bank1FrameCommandsRunTrigger(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
'''


def emit_source(bank: bytes, lo: list[int], hi: list[int], streams: list[int]) -> str:
	parts: list[str] = []
	parts += ['#include <avr/pgmspace.h>', '#include <string.h>', '#include "PunchOutBank1FrameCommands.h"', '', '/*', ' * Generated from local Rev-A ROM by tools/generate_bank1_framecmd_data.py.', ' * v32 adds conservative $C550 frame-command bindings for bank 1 / King Hippo.', ' * Proven frame codes come from bank-1 $B196 emissions after $C4E7 clears bit7.', ' */', '']
	parts.append(c_array_u16('kHIPPOFrameCmdPtrsLo', lo))
	parts.append('')
	parts.append(c_array_u16('kHIPPOFrameCmdPtrsHi', hi))
	parts.append('')
	for addr in streams:
		parts.append(c_array_u8(f'kBank1FrameCmd_{addr:04X}', bank[bank_addr(addr):bank_addr(addr) + STREAM_WINDOW]))
		parts.append('')
	parts += [
		'static const u8 kHIPPOProvenFrameCodes[] PROGMEM =',
		'{',
		'\t' + ','.join(f'0x{v:02X}' for v in PROVEN_CODES),
		'};',
		'',
		'typedef struct',
		'{',
		'\tu16 addr;',
		'\tu8 len;',
		'\tconst u8 *data;',
		'} PO_Bank1FrameCommandStream;',
		'',
		'static const PO_Bank1FrameCommandStream kBank1FrameCmdStreams[] PROGMEM =',
		'{',
	]
	for i, addr in enumerate(streams):
		parts.append(f'\t{{0x{addr:04X}, {STREAM_WINDOW}, kBank1FrameCmd_{addr:04X}}}' + (',' if i + 1 < len(streams) else ''))
	parts += [
		'};',
		'',
		'static const u16 *GetTable(u8 matchup, u8 high_table)',
		'{',
		'\t(void)matchup;',
		'\treturn high_table != 0 ? kHIPPOFrameCmdPtrsHi : kHIPPOFrameCmdPtrsLo;',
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
		'\t(void)matchup;',
		'\t*count = (u8)(sizeof(kHIPPOProvenFrameCodes) / sizeof(kHIPPOProvenFrameCodes[0]));',
		'\treturn kHIPPOProvenFrameCodes;',
		'}',
		'',
		'u8 PO_Bank1FrameCommandsHasData(u8 body_bank, u8 matchup)',
		'{',
		'\tif(body_bank != 0x01)',
		'\t{',
		'\t\treturn 0;',
		'\t}',
		'\treturn matchup == 0x00 ? 1 : 0;',
		'}',
		'',
		'u8 PO_Bank1FrameCommandsIsProvenCode(u8 matchup, u8 frame_code)',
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
		'u16 PO_Bank1FrameCommandsLookupPointer(u8 matchup, u8 frame_code)',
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
		'\tfor(i = 0; i < (u8)(sizeof(kBank1FrameCmdStreams) / sizeof(kBank1FrameCmdStreams[0])); i++)',
		'\t{',
		'\t\tPO_Bank1FrameCommandStream row;',
		'\t\tmemcpy_P(&row, &kBank1FrameCmdStreams[i], sizeof(row));',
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
		'u8 PO_Bank1FrameCommandsPointerStatus(u8 matchup, u8 frame_code)',
		'{',
		'\tu16 ptr;',
		'\tconst u8 *data;',
		'\tu8 len;',
		'',
		'\tif(frame_code == 0)',
		'\t{',
		'\t\treturn PO_BANK1_FRAMECMD_STATUS_NONE;',
		'\t}',
		'\tptr = PO_Bank1FrameCommandsLookupPointer(matchup, frame_code);',
		'\tif(PO_Bank1FrameCommandsIsProvenCode(matchup, frame_code) == 0)',
		'\t{',
		'\t\treturn PO_BANK1_FRAMECMD_STATUS_UNPROVEN;',
		'\t}',
		'\tif(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)',
		'\t{',
		'\t\treturn PO_BANK1_FRAMECMD_STATUS_MISSING;',
		'\t}',
		'\treturn PO_BANK1_FRAMECMD_STATUS_PROVEN;',
		'}',
		'',
		'u8 PO_Bank1FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)',
		'{',
		'\tu16 ptr;',
		'\tconst u8 *data;',
		'\tu8 len;',
		'',
		'\tptr = PO_Bank1FrameCommandsLookupPointer(matchup, frame_code);',
		'\tif(PO_Bank1FrameCommandsIsProvenCode(matchup, frame_code) == 0)',
		'\t{',
		'\t\tPO_FrameCommandVM_MarkUnproven(vm, frame_code, ptr);',
		'\t\treturn 0;',
		'\t}',
		'\tif(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)',
		'\t{',
		'\t\tPO_FrameCommandVM_MarkMissing(vm, ptr);',
		'\t\treturn 0;',
		'}',
		'\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_94, (u8)(ptr & 0xFF));',
		'\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_95, (u8)(ptr >> 8));',
		'\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_93, 0x00);',
		'\tPO_FrameCommandVM_LoadStreamAddress(vm, data, len, 0, ptr);',
		'\treturn 1;',
		'}',
		'',
		'u8 PO_Bank1FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size)',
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
		'}',
		'\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_94, (u8)(vm->pending_stream_addr & 0xFF));',
		'\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_95, (u8)(vm->pending_stream_addr >> 8));',
		'\tWriteRam(ram, ram_size, PO_FRAMECMD_RAM_93, vm->pending_pc);',
		'\tPO_FrameCommandVM_LoadStreamAddress(vm, data, len, vm->pending_pc, vm->pending_stream_addr);',
		'\tvm->pending_stream_change = 0;',
		'\treturn 1;',
		'}',
		'',
		'u8 PO_Bank1FrameCommandsRunTrigger(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)',
		'{',
		'\tu8 i;',
		'\tu8 result;',
		'',
		'\tif(vm->active == 0)',
		'\t{',
		'\t\tPO_Bank1FrameCommandsLoadForFrameCode(vm, matchup, frame_code, ram, ram_size);',
		'\t}',
		'\tresult = PO_FRAMECMD_RESULT_IDLE;',
		'\tfor(i = 0; i < PO_BANK1_FRAMECMD_MAX_TRIGGER_STEPS; i++)',
		'\t{',
		'\t\tif(vm->active == 0)',
		'\t\t{',
		'\t\t\tbreak;',
		'\t\t}',
		'\t\tresult = PO_FrameCommandVM_Frame(vm, ram, ram_size);',
		'\t\tPO_Bank1FrameCommandsResolvePending(vm, matchup, ram, ram_size);',
		'\t\tif(result != PO_FRAMECMD_RESULT_COMMAND && result != PO_FRAMECMD_RESULT_BRANCH)',
		'\t\t{',
		'\t\t\tbreak;',
		'\t\t}',
		'\t}',
		'\treturn result;',
		'}',
	]
	return "\n".join(parts) + "\n"


def emit_docs(out_dir: Path, lo: list[int], hi: list[int]) -> None:
	rows = ['# Bank 1 frame-command bindings', '', 'Generated from the local Rev-A ROM. v32 binds King Hippo frame-command streams through the modeled `$C4E7 -> $C550` path.', '', 'Proven normalized frame codes: `' + ' '.join(f'{v:02X}' for v in PROVEN_CODES) + '`.', '', '| code | pointer | status |', '|---:|---:|---|']
	csv = ['frame_code,pointer,status']
	for code in PROVEN_CODES:
		ptr = lookup(lo, hi, code)
		status = 'proven' if 0x8000 <= ptr <= 0x9FFF else 'missing'
		rows.append(f'| `${code:02X}` | `${ptr:04X}` | {status} |')
		csv.append(f'{code:02X},{ptr:04X},{status}')
	(out_dir / 'bank1_frame_command_bindings.md').write_text('\n'.join(rows) + '\n')
	(out_dir / 'bank1_frame_command_binding_trace.csv').write_text('\n'.join(csv) + '\n')


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument('rom', help='Mike Tyson Punch-Out Rev-A .nes ROM')
	ap.add_argument('--out-src', default='src')
	ap.add_argument('--out-docs', default='docs')
	args = ap.parse_args()

	prg = read_prg(Path(args.rom))
	bank = prg[BANK_ID * 0x2000:(BANK_ID + 1) * 0x2000]
	lo = ptr_table(bank, LO_TABLE)
	hi = ptr_table(bank, HI_TABLE)
	streams = sorted({lookup(lo, hi, code) for code in PROVEN_CODES if 0x8000 <= lookup(lo, hi, code) <= 0x9FFF})

	out_src = Path(args.out_src)
	out_docs = Path(args.out_docs)
	out_src.mkdir(parents=True, exist_ok=True)
	out_docs.mkdir(parents=True, exist_ok=True)
	(out_src / 'PunchOutBank1FrameCommands.h').write_text(emit_header())
	(out_src / 'PunchOutBank1FrameCommands.c').write_text(emit_source(bank, lo, hi, streams))
	emit_docs(out_docs, lo, hi)
	print(f'wrote bank-1 frame-command data for {len(PROVEN_CODES)} codes, {len(streams)} streams')


if __name__ == '__main__':
	main()
