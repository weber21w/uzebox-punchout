#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

MATCHUPS = {
	0x00: ('Glass Joe', 0x8AEF, 0x8B23),
	0x10: ('Don Flamenco 1', 0x8B27, 0x8B5B),
	0x20: ('Don Flamenco 2', 0x8B27, 0x8B5B),
}

PROVEN_CODES = {
	0x00: {0x01, 0x02, 0x10, 0x15, 0x16, 0x19, 0x40, 0x41},
	0x10: {0x01, 0x02, 0x10, 0x15, 0x16, 0x17, 0x18, 0x19, 0x40, 0x41},
	0x20: {0x01, 0x02, 0x10, 0x15, 0x16, 0x17, 0x18, 0x19, 0x40, 0x41},
}


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if len(data) < 16 or data[:4] != b'NES\x1a':
		raise SystemExit('ERROR: not an iNES ROM')
	trainer = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 16 * 1024
	return data[16 + trainer:16 + trainer + prg_size]


def read_ptr(prg0: bytes, table: int, index: int) -> int:
	off = (table - 0x8000) + index * 2
	return prg0[off] | (prg0[off + 1] << 8)


def classify(matchup: int, code: int, ptr: int) -> str:
	if code in PROVEN_CODES[matchup]:
		return 'proven'
	if not (0x8000 <= ptr <= 0x9FFF):
		return 'invalid_ptr'
	return 'plausible_unproven'


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument('rom', type=Path)
	ap.add_argument('--csv', action='store_true')
	args = ap.parse_args()
	prg0 = read_prg(args.rom)[:0x2000]
	rows = []
	for matchup, (name, lo_table, hi_table) in MATCHUPS.items():
		for high, table in ((0, lo_table), (1, hi_table)):
			for index in range(64):
				code = index | (0x40 if high else 0x00)
				ptr = read_ptr(prg0, table, index)
				rows.append({
					'matchup': f'{matchup:02X}',
					'name': name,
					'table_kind': 'high' if high else 'low',
					'frame_code': f'{code:02X}',
					'index': f'{index:02X}',
					'ptr': f'{ptr:04X}',
					'status': classify(matchup, code, ptr),
				})
	if args.csv:
		w = csv.DictWriter(sys.stdout, fieldnames=['matchup','name','table_kind','frame_code','index','ptr','status'])
		w.writeheader()
		w.writerows(rows)
	else:
		for r in rows:
			print(f"{r['name']:15s} {r['table_kind']:4s} code=${r['frame_code']} idx=${r['index']} ptr=${r['ptr']} {r['status']}")

if __name__ == '__main__':
	main()
