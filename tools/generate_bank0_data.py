#!/usr/bin/env python3
"""Generate compact bank-0 opponent command metadata from a local ROM.

This emits the ROM-derived ptr3 command rows plus the current isolated decoder
layer. The generated rows are factual ROM data; the decoder remains provisional
until the original 6502 consumer routine is fully transliterated.
"""

from __future__ import annotations

import argparse
from pathlib import Path

BANK0_MATCHES = [
	("Glass Joe", "GLASS_JOE", 0x00, 0x92B6, 0x9316),
	("Don Flamenco 1", "DON1", 0x10, 0x92D6, 0x94C3),
	("Don Flamenco 2", "DON2", 0x20, 0x92F6, 0x9523),
]

GROUP_COUNT = 8

HEADER_TEXT = '''#pragma once

#include <uzebox.h>
#include "PunchOutOpponents.h"

#define PO_BANK0_GROUP_COUNT\t8

#define PO_BANK0_CMD_CLASS_UNKNOWN\t0
#define PO_BANK0_CMD_CLASS_ATTACK\t1
#define PO_BANK0_CMD_CLASS_TELL\t\t2
#define PO_BANK0_CMD_CLASS_RECOVER\t3
#define PO_BANK0_CMD_CLASS_OPEN\t\t4

typedef struct
{
\tu8 op;
\tu8 a;
\tu8 b;
\tu8 c;
} PO_Bank0CommandGroup;

typedef struct
{
\tu8 cmd_class;
\tu8 family;
\tu8 phase_marker;
\tu8 duration;
\tu8 action;
\tu8 flags;
\tu8 next_index;
} PO_Bank0DecodedCommand;

u8 PO_Bank0HasGeneratedData(u8 body_bank, u8 matchup);
void PO_Bank0GetCommandGroup(u8 matchup, u8 index, PO_Bank0CommandGroup *dst);
void PO_Bank0DecodeCommand(u8 matchup, u8 index, PO_Bank0CommandGroup *group, PO_Bank0DecodedCommand *decoded);
void PO_Bank0BuildEvent(u8 matchup, u8 index, PO_Bank0CommandGroup *group, PO_OpponentEvent *event);
'''

SOURCE_TAIL = r'''
static u8 ClampDuration(u8 v, u8 lo, u8 hi)
{
	if(v < lo)
	{
		return lo;
	}
	if(v > hi)
	{
		return hi;
	}
	return v;
}

static u8 GetBank0Family(u8 matchup)
{
	if(matchup == 0x10)
	{
		return 0x1A;
	}
	if(matchup == 0x20)
	{
		return 0x1C;
	}
	return 0x11;
}

static u8 Bank0AttackAction(u8 matchup, u8 index)
{
	u8 left;

	left = (index & 1) == 0 ? 1 : 0;
	if(matchup == 0x00)
	{
		return left != 0 ? PO_OPP_JAB_LEFT : PO_OPP_JAB_RIGHT;
	}
	return left != 0 ? PO_OPP_HOOK_LEFT : PO_OPP_HOOK_RIGHT;
}

u8 PO_Bank0HasGeneratedData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x00)
	{
		return 0;
	}
	return (matchup == 0x00 || matchup == 0x10 || matchup == 0x20) ? 1 : 0;
}

void PO_Bank0GetCommandGroup(u8 matchup, u8 index, PO_Bank0CommandGroup *dst)
{
	const PO_Bank0CommandGroup *src;

	index &= (PO_BANK0_GROUP_COUNT - 1);
	src = kBank0GLASS_JOEGroups;
	if(matchup == 0x10)
	{
		src = kBank0DON1Groups;
	}
	else if(matchup == 0x20)
	{
		src = kBank0DON2Groups;
	}
	memcpy_P(dst, &src[index], sizeof(PO_Bank0CommandGroup));
}

void PO_Bank0DecodeCommand(u8 matchup, u8 index, PO_Bank0CommandGroup *group, PO_Bank0DecodedCommand *decoded)
{
	u8 family;

	family = GetBank0Family(matchup);
	decoded->cmd_class = PO_BANK0_CMD_CLASS_UNKNOWN;
	decoded->family = family;
	decoded->phase_marker = group->c;
	decoded->duration = 12;
	decoded->action = PO_OPP_IDLE;
	decoded->flags = PO_OPP_FLAG_BANK0_PROFILE | PO_OPP_FLAG_ROM_DERIVED;
	decoded->next_index = PO_OPP_EVENT_NEXT_AUTO;

	if(group->op != family)
	{
		decoded->duration = 16;
		decoded->flags |= PO_OPP_FLAG_CAN_BE_HIT;
		return;
	}

	if(group->c == 0x36)
	{
		decoded->cmd_class = PO_BANK0_CMD_CLASS_TELL;
		decoded->action = PO_OPP_TELL;
		decoded->duration = ClampDuration((u8)(10 + (group->a & 0x1F)), 12, 42);
		decoded->flags |= PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_HEAD_OPEN |
			PO_OPP_FLAG_MAJOR_TELL | PO_OPP_FLAG_COUNTER_STAR;
		return;
	}

	if(group->c == 0x08)
	{
		decoded->cmd_class = PO_BANK0_CMD_CLASS_RECOVER;
		decoded->action = PO_OPP_IDLE;
		decoded->duration = ClampDuration((u8)(14 + (group->b & 0x1F)), 16, 48);
		decoded->flags |= PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_HEAD_OPEN;
		return;
	}

	if(group->c == 0x8F)
	{
		decoded->cmd_class = PO_BANK0_CMD_CLASS_ATTACK;
		decoded->action = Bank0AttackAction(matchup, index);
		decoded->duration = ClampDuration((u8)(4 + ((group->a ^ group->b) & 0x0F)), 5, 14);
		decoded->flags |= PO_OPP_FLAG_CAN_HIT_MAC;
		return;
	}

	decoded->cmd_class = PO_BANK0_CMD_CLASS_OPEN;
	decoded->action = PO_OPP_IDLE;
	decoded->duration = ClampDuration((u8)(18 + (group->b & 0x0F)), 18, 42);
	decoded->flags |= PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN;
}

void PO_Bank0BuildEvent(u8 matchup, u8 index, PO_Bank0CommandGroup *group, PO_OpponentEvent *event)
{
	PO_Bank0DecodedCommand decoded;

	PO_Bank0DecodeCommand(matchup, index, group, &decoded);
	event->action = decoded.action;
	event->duration = decoded.duration;
	event->flags = decoded.flags;
	event->next_index = decoded.next_index;
}
'''


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if len(data) < 16 or data[:4] != b"NES\x1a":
		raise SystemExit("ERROR: not an iNES ROM")
	trainer_size = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 16 * 1024
	return data[16 + trainer_size:16 + trainer_size + prg_size]


def read_groups(bank0: bytes, ptr3: int) -> list[tuple[int, int, int, int]]:
	base = ptr3 - 0x8000
	rows = []
	for i in range(GROUP_COUNT):
		rows.append(tuple(bank0[base + i * 4:base + i * 4 + 4]))
	return rows


def read_profile_head(bank0: bytes, ptr4: int) -> bytes:
	return bank0[ptr4 - 0x8000:ptr4 - 0x8000 + 16]


def write_source(src_dir: Path, all_groups: dict[str, list[tuple[int, int, int, int]]]) -> None:
	lines: list[str] = []
	lines.append('#include <avr/pgmspace.h>')
	lines.append('#include <string.h>')
	lines.append('#include "PunchOutBank0Generated.h"')
	lines.append('')
	lines.append('/* Generated by tools/generate_bank0_data.py from a local Rev-A ROM. */')
	lines.append('')
	for _name, cname, _matchup, _ptr3, _ptr4 in BANK0_MATCHES:
		lines.append(f'static const PO_Bank0CommandGroup kBank0{cname}Groups[PO_BANK0_GROUP_COUNT] PROGMEM =')
		lines.append('{')
		for i, (op, a, b, c) in enumerate(all_groups[cname]):
			lines.append(f'\t{{0x{op:02X}, 0x{a:02X}, 0x{b:02X}, 0x{c:02X}}},\t/* {i} */')
		lines.append('};')
		lines.append('')
	lines.append(SOURCE_TAIL.strip('\n'))
	src_dir.joinpath('PunchOutBank0Generated.c').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def write_doc(doc_dir: Path, all_groups: dict[str, list[tuple[int, int, int, int]]], profiles: dict[str, bytes]) -> None:
	lines: list[str] = []
	lines.append('# Bank-0 generated command data')
	lines.append('')
	lines.append('Generated by `tools/generate_bank0_data.py` from a local Rev-A ROM.')
	lines.append('')
	lines.append('The 4-byte `ptr3` rows are factual ROM data. The C decoder is intentionally isolated and provisional.')
	lines.append('')
	lines.append('Current class IDs shown in the debug renderer:')
	lines.append('')
	lines.append('- `0`: unknown/family mismatch')
	lines.append('- `1`: attack/action marker `$8F`')
	lines.append('- `2`: tell/counter marker `$36`')
	lines.append('- `3`: recovery/open marker `$08`')
	lines.append('- `4`: other open window fallback')
	lines.append('')
	for name, cname, _matchup, ptr3, ptr4 in BANK0_MATCHES:
		lines.append(f'## {name}')
		lines.append('')
		lines.append(f'`ptr3=${ptr3:04X}`, `ptr4=${ptr4:04X}`')
		lines.append('')
		lines.append('```text')
		for i, (op, a, b, c) in enumerate(all_groups[cname]):
			phase = '$8F/action' if c == 0x8F else '$36/tell' if c == 0x36 else '$08/recover' if c == 0x08 else 'unknown'
			lines.append(f'{i}: {op:02X} {a:02X} {b:02X} {c:02X}  ; {phase}')
		lines.append('```')
		lines.append('')
		lines.append('`ptr4` first 16 bytes:')
		lines.append('')
		lines.append('```text')
		lines.append(' '.join(f'{b:02X}' for b in profiles[cname]))
		lines.append('```')
		lines.append('')
	doc_dir.joinpath('bank0_generated_data.md').write_text('\n'.join(lines), encoding='utf-8')


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument('rom', type=Path)
	parser.add_argument('--src-dir', type=Path, default=Path('src'))
	parser.add_argument('--doc-dir', type=Path, default=Path('docs'))
	args = parser.parse_args()

	prg = read_prg(args.rom)
	bank0 = prg[:8192]
	all_groups = {}
	profiles = {}
	for _name, cname, _matchup, ptr3, ptr4 in BANK0_MATCHES:
		all_groups[cname] = read_groups(bank0, ptr3)
		profiles[cname] = read_profile_head(bank0, ptr4)

	args.src_dir.mkdir(parents=True, exist_ok=True)
	args.doc_dir.mkdir(parents=True, exist_ok=True)
	args.src_dir.joinpath('PunchOutBank0Generated.h').write_text(HEADER_TEXT, encoding='utf-8')
	write_source(args.src_dir, all_groups)
	write_doc(args.doc_dir, all_groups, profiles)


if __name__ == '__main__':
	main()
