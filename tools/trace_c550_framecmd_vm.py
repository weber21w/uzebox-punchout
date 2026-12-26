#!/usr/bin/env python3
import argparse
import csv
import sys

class VM:
	def __init__(self, stream):
		self.stream = stream
		self.pc = 0
		self.ram = [0] * 0x800
		self.active = True
		self.ram[0x04D0] = 0x30
		self.ram[0x04D1] = 0x40
		self.ram[0x04D2] = 0x04
		self.ram[0x04D3] = 0x04
		self.ram[0x05B8] = 0x08
		self.ram[0x05B9] = 0x08
		self.ram[0x05BA] = 0x00
		self.ram[0x05BB] = 0x00
		self.ram[0x05BC] = 0x00

	def rb(self, a):
		return self.ram[a] if 0 <= a < len(self.ram) else 0

	def wb(self, a, v):
		if 0 <= a < len(self.ram):
			self.ram[a] = v & 0xff

	def sb(self, pc):
		return self.stream[pc] if pc < len(self.stream) else 0

	def move_toward(self, cur, dst, step):
		step = step or 1
		if cur < dst:
			return min(dst, cur + step)
		if cur > dst:
			return max(dst, cur - step)
		return cur

	def step(self):
		if not self.active or self.pc >= len(self.stream):
			self.active = False
			return 'empty'
		pc0 = self.pc
		cmd = self.sb(self.pc)
		high, low = cmd >> 4, cmd & 0xf
		self.wb(0x93, (self.pc + 1) & 0xff)
		res = 'cmd'
		if high == 0:
			self.wb(0x92, low); self.wb(0xA1, self.sb(self.pc + 1)); self.wb(0xA0, 0x80); self.pc += 2; res = 'wait'
		elif high == 1:
			self.wb(0x92, low); self.wb(0xA1, self.sb(self.pc + 1)); self.wb(0xA0, 0x80); self.wb(0xB0, self.sb(self.pc + 2)); self.wb(0xB1, self.sb(self.pc + 3)); self.pc += 4; res = 'wait'
		elif high == 3:
			target = self.sb(self.pc + 1)
			# branch predicate is intentionally simplified here; C code models $AEAB separately.
			self.pc = target if low == 0xf else self.pc + 2
			res = 'branch' if low == 0xf else 'cmd'
		elif high == 6:
			self.wb(0x92, low); self.wb(0xB0, self.sb(self.pc + 1)); self.wb(0xA0, 1); self.pc += 2; res = 'wait'
		elif high == 8:
			self.wb(0x92, self.sb(self.pc + 1)); self.pc += 2; res = 'wait'
		elif high == 0xA:
			self.wb(0x92, low)
			self.wb(0xB0, self.move_toward(self.rb(0xB0), self.rb(0x04D0), self.rb(0x04D2)))
			self.wb(0xB1, self.move_toward(self.rb(0xB1), self.rb(0x04D1), self.rb(0x04D3)))
			if self.rb(0xB0) == self.rb(0x04D0) and self.rb(0xB1) == self.rb(0x04D1):
				self.pc = self.sb(self.pc + 1); res = 'branch'
			else:
				self.pc += 2; res = 'wait'
		else:
			self.pc += 1
		self.wb(0x93, self.pc)
		return dict(pc=f'{pc0:02X}', cmd=f'{cmd:02X}', hi=f'{high:X}', lo=f'{low:X}', result=res,
			newpc=f'{self.pc:02X}', r92=f'{self.rb(0x92):02X}', a0=f'{self.rb(0xA0):02X}',
			a1=f'{self.rb(0xA1):02X}', b0=f'{self.rb(0xB0):02X}', b1=f'{self.rb(0xB1):02X}')

def parse_stream(s):
	return [int(x, 16) for x in s.replace(',', ' ').split()]

def main():
	ap = argparse.ArgumentParser()
	ap.add_argument('--stream', default='03 44 13 11 22 86 20 A2 00 8F 00')
	ap.add_argument('--steps', type=int, default=12)
	ap.add_argument('--csv', action='store_true')
	args = ap.parse_args()
	vm = VM(parse_stream(args.stream))
	rows = []
	for _ in range(args.steps):
		r = vm.step()
		if r == 'empty':
			break
		rows.append(r)
	if args.csv:
		w = csv.DictWriter(sys.stdout, fieldnames=['pc','cmd','hi','lo','result','newpc','r92','a0','a1','b0','b1'])
		w.writeheader(); w.writerows(rows)
	else:
		for r in rows:
			print(' '.join(f'{k}={v}' for k, v in r.items()))

if __name__ == '__main__':
	main()
