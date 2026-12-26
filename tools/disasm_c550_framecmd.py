#!/usr/bin/env python3
import argparse
from pathlib import Path

C550_TABLE = [
	(0x0, '$C58D', 'set $92=low, load $A1, set $A0=$80'),
	(0x1, '$C59B', 'set $92=low, load $A1/$B0/$B1, set $A0=$80'),
	(0x2, '$C5B3', 'set $92=low; nonzero low loads $B0/$B1'),
	(0x3, '$C5B7', 'conditional branch through $AEAB'),
	(0x4, '$C5C8', 'set $A2=1 then handler 0'),
	(0x5, '$C5CE', 'set $A2=1 then handler 1'),
	(0x6, '$C5D4', 'set $92=low, step/load $B0, set $A0=1'),
	(0x7, '$C5E6', 'repeat-count wrapper then handler 6'),
	(0x8, '$C5F9', 'load immediate delay byte into $92'),
	(0x9, '$C600', 'copy low bytes into RAM destination'),
	(0xA, '$C61E', 'move $B0/$B1 toward $04D0/$04D1 using $04D2/$04D3'),
	(0xB, '$C670', '$B?-$E? stream/control subdispatch'),
	(0xC, '$C670', '$B?-$E? stream/control subdispatch'),
	(0xD, '$C670', '$B?-$E? stream/control subdispatch'),
	(0xE, '$C670', '$B?-$E? stream/control subdispatch'),
	(0xF, '$C720', 'secondary subdispatch'),
]

BE_SUB = [
	(0x0, '$C68E', 'call-like stream switch; save $94/$95/$93 in $9E/$9F/$9D'),
	(0x1, '$C6AA', 'return from call-like stream switch'),
	(0x4, '$C6BD', 'load $92 from $0581'),
	(0x5, '$C6C3', 'clear $97 and continue'),
	(0x6, '$C6CA', 'clear bit 5 of $10, set $80=$08'),
	(0x7, '$C6D7', 'set bit 5 of $10, set $80=$10'),
	(0x8, '$C6DF', 'absolute RAM compare and branch'),
	(0x9, '$C6EA', 'clock enable/temp-stop update through $0300/$0301/$0306'),
	(0xC, '$C70C', 'score digit/control write to $F0+(operand&3)'),
]

F_SUB = [
	(0x0, '$C744', '$98 branch-list wait/select; holds command when not ready'),
	(0x1, '$C770', 'stream switch: low, high, pc'),
	(0x2, '$C784', 'zero-page RAM compare and branch'),
	(0x3, '$C7A7', 'decrement $96 loop counter and branch'),
	(0x4, '$C7B6', 'force $90=$81'),
	(0x5, '$C7BB', 'load $96 loop counter'),
	(0x6, '$C7C2', 'load $B4/$B5 pair'),
	(0x7, '$C7D1', 'load four bytes into $B6-$B9'),
	(0x8, '$C7E1', 'increment $53 twice, set $52'),
	(0x9, '$C7EA', 'set $97=1 and continue'),
	(0xA, '$C7F1', 'store immediate byte through zero-page pointer'),
	(0xB, '$C806', 'copy $0585 to $4A'),
	(0xC, '$C80C', 'wait on $4A'),
	(0xD, '$C816', 'load $5A'),
	(0xE, '$C81D', 'set $91=$82'),
	(0xF, '$C821', 'set $91=$83 and hold PC'),
]

def prg_offset(cpu_addr: int) -> int:
	# Fixed $A000-$FFFF bank region starts at PRG offset $1A000 in this 128 KiB ROM.
	return 0x1A000 + (cpu_addr - 0xA000)

def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument('rom')
	ap.add_argument('--markdown', action='store_true')
	args = ap.parse_args()
	data = Path(args.rom).read_bytes()
	prg_size = data[4] * 0x4000
	prg = data[16:16 + prg_size]
	base = prg_offset(0xC562)
	raw = prg[base:base + 32]
	entries = []
	for i in range(16):
		lo, hi = raw[i * 2], raw[i * 2 + 1]
		entries.append((i, (hi << 8) | lo))
	if args.markdown:
		print('# $C550 frame-command dispatch table')
		print()
		print('| high nibble | handler | modeled meaning |')
		print('|---:|---:|---|')
		for high, handler, meaning in C550_TABLE:
			actual = entries[high][1]
			print(f'| `${high:X}` | `${actual:04X}` | {meaning} |')
		print()
		print('## `$B?-$E?` secondary subdispatch')
		print()
		print('| low nibble | handler | modeled meaning |')
		print('|---:|---:|---|')
		for low, handler, meaning in BE_SUB:
			print(f'| `${low:X}` | `{handler}` | {meaning} |')
		print()
		print('## `$F?` secondary subdispatch')
		print()
		print('| low nibble | handler | modeled meaning |')
		print('|---:|---:|---|')
		for low, handler, meaning in F_SUB:
			print(f'| `${low:X}` | `{handler}` | {meaning} |')
	else:
		for high, addr in entries:
			print(f'{high:X}: ${addr:04X} - {C550_TABLE[high][2]}')

if __name__ == '__main__':
	main()
