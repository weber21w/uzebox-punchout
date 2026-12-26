#!/usr/bin/env python3
from pathlib import Path
import argparse


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if data[:4] != b'NES\x1a':
		raise SystemExit('not an iNES ROM')
	trainer = 512 if data[6] & 4 else 0
	prg_size = data[4] * 0x4000
	return data[16 + trainer:16 + trainer + prg_size]


def fixed_off(cpu: int) -> int:
	# Rev-A Punch-Out fixed bank $C000-$DFFF is 8 KiB PRG bank 14.
	return 14 * 8192 + (cpu - 0xC000)


def read_table(prg: bytes, cpu: int) -> list[int]:
	o = fixed_off(cpu)
	return [prg[o + i * 2] | (prg[o + i * 2 + 1] << 8) for i in range(16)]


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument('rom', type=Path)
	args = ap.parse_args()
	prg = read_prg(args.rom)
	be = read_table(prg, 0xC674)
	fs = read_table(prg, 0xC724)
	print('table,low,handler,status')
	valid_be = {0,1,4,5,6,7,8,9,0xC}
	for i, addr in enumerate(be):
		status = 'used' if i in valid_be else 'invalid_or_code_overlap'
		print(f'B-E,{i:X},{addr:04X},{status}')
	for i, addr in enumerate(fs):
		print(f'F,{i:X},{addr:04X},used')


if __name__ == '__main__':
	main()
