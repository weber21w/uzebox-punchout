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


def bank0(prg: bytes, addr: int) -> int:
	return addr - 0x8000


def read_ptr(prg0: bytes, table: int, index: int) -> int:
	off = bank0(prg0, table) + index * 2
	return prg0[off] | (prg0[off + 1] << 8)


def first_bytes(prg0: bytes, ptr: int, n: int = 12) -> str:
	if not (0x8000 <= ptr <= 0x9fff):
		return ''
	off = bank0(prg0, ptr)
	return ' '.join(f'{b:02X}' for b in prg0[off:off + n])


def status(matchup: int, frame_code: int, ptr: int) -> str:
	if frame_code == 0:
		return 'none'
	if frame_code not in PROVEN_CODES[matchup]:
		return 'unproven'
	if not (0x8000 <= ptr <= 0x9fff):
		return 'missing'
	return 'proven'


def row(prg0: bytes, matchup: int, frame_code: int) -> dict[str, str]:
	name, lo_table, hi_table = MATCHUPS[matchup]
	high = 1 if frame_code >= 0x40 else 0
	index = frame_code & 0x3f
	table = hi_table if high else lo_table
	ptr = read_ptr(prg0, table, index)
	return {
		'matchup': f'{matchup:02X}',
		'name': name,
		'frame_code': f'{frame_code:02X}',
		'status': status(matchup, frame_code, ptr),
		'table': f'{table:04X}',
		'index': f'{index:02X}',
		'ptr': f'{ptr:04X}',
		'first_bytes': first_bytes(prg0, ptr),
	}


def parse_codes(text: str, matchup: int | None = None) -> list[int]:
	if text == 'proven':
		if matchup is not None:
			return sorted(PROVEN_CODES[matchup])
		out: list[int] = []
		for codes in PROVEN_CODES.values():
			for code in codes:
				if code not in out:
					out.append(code)
		return sorted(out)
	return [int(x, 16) for x in text.replace(',', ' ').split()]


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument('rom', type=Path)
	ap.add_argument('--codes', default='proven', help='hex list, or "proven"')
	ap.add_argument('--csv', action='store_true')
	args = ap.parse_args()
	prg0 = read_prg(args.rom)[:0x2000]
	rows = []
	for matchup in (0x00, 0x10, 0x20):
		for code in parse_codes(args.codes, matchup if args.codes == 'proven' else None):
			rows.append(row(prg0, matchup, code))
	if args.csv:
		w = csv.DictWriter(sys.stdout, fieldnames=['matchup','name','frame_code','status','table','index','ptr','first_bytes'])
		w.writeheader()
		w.writerows(rows)
	else:
		for r in rows:
			print(f"{r['name']:15s} match=${r['matchup']} code=${r['frame_code']} {r['status']:8s} table=${r['table']} idx=${r['index']} -> ptr=${r['ptr']}  {r['first_bytes']}")

if __name__ == '__main__':
	main()
