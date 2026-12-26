#!/usr/bin/env python3
from pathlib import Path

LO=0x871B
HI=0x8751
PROVEN=[0x01,0x02,0x10,0x15,0x16,0x17,0x18,0x19,0x1A,0x40,0x41]

def read_prg(path):
	data=Path(path).read_bytes()
	trainer=512 if (data[6] & 0x04) else 0
	prg_size=data[4]*0x4000
	return data[16+trainer:16+trainer+prg_size]

def main():
	import argparse
	ap=argparse.ArgumentParser()
	ap.add_argument('rom')
	ap.add_argument('--csv', action='store_true')
	args=ap.parse_args()
	bank=read_prg(args.rom)[0x2000:0x4000]
	def rb(a): return bank[a-0x8000]
	def u16(a): return rb(a)|(rb(a+1)<<8)
	if args.csv:
		print('frame_code,pointer,status')
	else:
		print('King Hippo bank-1 C550 frame-command binding')
	for c in PROVEN:
		table=HI if c>=0x40 else LO
		ptr=u16(table+(c&0x3f)*2)
		status='proven' if 0x8000<=ptr<=0x9fff else 'missing'
		if args.csv:
			print(f'{c:02X},{ptr:04X},{status}')
		else:
			print(f'${c:02X} -> ${ptr:04X} {status}')

if __name__ == '__main__':
	main()
