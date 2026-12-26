#!/usr/bin/env python3
"""Frame-cadence trace for the bank-0 Punch-Out opponent VM.

This mirrors the v9 scaffold path:
  $B10A/$B139 selector check once per frame
  $39 decrement once per frame
  $B196 stream dispatch only when that decrement reaches zero

It is a trace aid, not a full NES emulator.
"""

from __future__ import annotations

import argparse
from pathlib import Path

STREAMS = {
	0x9473: 96,
	0x9496: 96,
	0x949A: 96,
	0x94B9: 96,
	0x9782: 96,
	0x978F: 96,
	0x9798: 96,
	0x97A2: 96,
	0x97BC: 96,
	0x97CB: 96,
}

SCHED = {
	"glass": [
		[0x73,0x94,0x9A,0x94,0x00,0x18,0x81,0x50,0x80,0xFF,0x80,0x00,0x00,0x00,0x00,0x00],
		[0x9A,0x94,0x96,0x94,0x00,0x18,0x81,0x50,0x80,0xFF,0x80,0x00,0x00,0x00,0x00,0x00],
		[0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00],
		[0xB9,0x94,0x9A,0x94,0x00,0x18,0x81,0x50,0x80,0xFF,0x80,0x00,0x00,0x00,0x00,0x00],
	],
	"don1": [
		[0x82,0x97,0x98,0x97,0x00,0x0F,0x69,0x38,0xFF,0xFF,0xFF,0xFF,0x00,0x00,0x00,0x00],
		[0x9A,0x94,0x9A,0x94,0x00,0x0F,0x69,0x38,0xFF,0xFF,0xFF,0xFF,0x00,0x00,0x00,0x00],
		[0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00],
		[0x8F,0x97,0x9A,0x94,0x00,0x0F,0x69,0x38,0xFF,0xFF,0xFF,0xFF,0x00,0x00,0x00,0x00],
	],
	"don2": [
		[0xA2,0x97,0x9A,0x94,0x00,0x09,0x39,0x38,0x80,0x80,0x80,0x00,0x00,0x00,0x00,0x00],
		[0x9A,0x94,0xCB,0x97,0x00,0x09,0x39,0x38,0x80,0x80,0xF8,0x00,0x00,0x00,0x00,0x00],
		[0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00],
		[0x8F,0x97,0xBC,0x97,0x00,0x09,0x39,0x38,0x80,0x80,0xF8,0x00,0x00,0x00,0x00,0x00],
	],
}

MATCHUP = {"glass": 0x00, "don1": 0x10, "don2": 0x20}


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if data[:4] != b"NES\x1A":
		raise SystemExit("not an iNES ROM")
	return data[16:16 + data[4] * 0x4000]


def stream_data(prg: bytes, addr: int) -> bytes:
	length = STREAMS.get(addr)
	if length is None:
		return bytes()
	return prg[addr - 0x8000:addr - 0x8000 + length]


def cls(matchup: int, code: int) -> str:
	if matchup == 0x00:
		if code == 0x96:
			return "attack"
		if code in (0x95, 0x99):
			return "tell/open"
		return "open"
	if code in (0x96, 0x97):
		return "attack"
	if code == 0x99:
		return "tell"
	if code == 0x98:
		return "recover"
	if code == 0x95:
		return "open"
	return "unknown"


def next_rng(v: int) -> int:
	v ^= (v << 3) & 0xFF
	v ^= v >> 5
	v ^= (v << 1) & 0xFF
	return v or 0x5D


def branch_carry_set_from_aeab(mask: int, rng: int) -> bool:
	if mask == 0x0F:
		return True
	sample = rng & 0x0F
	if mask == sample:
		return False
	return mask > sample


def copy_scheduler(match: str) -> dict[int, int]:
	ram: dict[int, int] = {}
	for row, data in enumerate(SCHED[match]):
		base = 0x0500 + (row << 5)
		for col, value in enumerate(data):
			ram[base + col] = value
	return ram


def r(ram: dict[int, int], addr: int) -> int:
	return ram.get(addr, 0) & 0xFF


def w(ram: dict[int, int], addr: int, value: int) -> None:
	ram[addr] = value & 0xFF


def word(ram: dict[int, int], addr: int) -> int:
	return r(ram, addr) | (r(ram, addr + 1) << 8)


def select_action_set(ram: dict[int, int], selected: int) -> tuple[int, int]:
	masked = selected & 0x07
	base = (masked & 0x06) << 4
	pair = (masked & 0x01) << 1
	ptr = word(ram, 0x0500 + base + pair)
	w(ram, 0x35, masked)
	w(ram, 0x3B, ptr & 0xFF)
	w(ram, 0x3C, ptr >> 8)
	w(ram, 0x3A, 0)
	w(ram, 0x37, 0)
	w(ram, 0x39, 1)
	w(ram, 0x0584, r(ram, 0x0504 + base))
	w(ram, 0x0580, r(ram, 0x0505 + base))
	w(ram, 0x0581, r(ram, 0x0505 + base))
	w(ram, 0x0582, r(ram, 0x0506 + base) & 0x07)
	w(ram, 0x0583, (r(ram, 0x0506 + base) & 0xF8) >> 3)
	for i in range(8):
		w(ram, 0x0585 + i, r(ram, 0x0507 + base + i))
	w(ram, 0x36, 0x80)
	return masked, ptr


def try_select(ram: dict[int, int]) -> tuple[str, int, int] | None:
	if (r(ram, 0x90) & 0x7F) != 0x01:
		return None
	a = r(ram, 0x36)
	if a & 0x80:
		return None
	if a == 0:
		req = r(ram, 0x37)
		if (req & 0x80) == 0:
			return None
		selected = req
	elif a & 0x01:
		selected = 0x01
	elif a & 0x02:
		selected = 0x07
	elif a & 0x04:
		selected = 0x06
	elif a & 0x08:
		selected = 0x02
	else:
		return None
	masked, ptr = select_action_set(ram, selected)
	return ("select", masked, ptr)


def run_until_event(prg: bytes, matchup: int, ram: dict[int, int], stream: int, off: int, rng: int) -> tuple[int, str, str]:
	data = stream_data(prg, stream)
	loop_guard = 0
	loop = r(ram, 0x3D)
	while loop_guard < 16:
		loop_guard += 1
		if not data or off >= len(data) or data[off] == 0:
			return 0, "restart", "end/00"
		op = data[off]
		lo = op & 0x0F
		hi = op >> 4
		pc = stream + off
		if op < 0x80 and hi == 0:
			code = data[off + 1]
			w(ram, 0x39, lo)
			w(ram, 0x90, code)
			w(ram, 0x92, 1)
			return off + 2, "event", f"{pc:04X}: {op:02X} {code:02X} FRAME $39={lo:02X} $90={code:02X} {cls(matchup, code)}"
		if op < 0x80 and hi == 1:
			branch = data[off + 1]
			take = branch_carry_set_from_aeab(lo, rng)
			off = branch if take else off + 2
			continue
		if op < 0x80 and hi == 2:
			code = data[off + 1 + (rng & 7)]
			w(ram, 0x39, lo)
			w(ram, 0x90, code)
			w(ram, 0x92, 1)
			return off + 9, "event", f"{pc:04X}: {op:02X} RANDOM $39={lo:02X} $90={code:02X} {cls(matchup, code)}"
		if op < 0x90:
			if lo == 0:
				timer = data[off + 1]
				w(ram, 0x39, timer)
				return off + 2, "event", f"{pc:04X}: 80 DELAY $39={timer:02X} $90={r(ram, 0x90):02X} {cls(matchup, r(ram, 0x90))}"
			if lo == 1:
				a, b = data[off + 1], data[off + 2]
				timer = a if (rng & 0x80) else b
				w(ram, 0x39, timer)
				return off + 3, "event", f"{pc:04X}: 81 RAND_DELAY $39={timer:02X} $90={r(ram, 0x90):02X} {cls(matchup, r(ram, 0x90))}"
			w(ram, 0x39, lo << 2)
			return off + 1, "event", f"{pc:04X}: 8N DELAY $39={r(ram, 0x39):02X} $90={r(ram, 0x90):02X} {cls(matchup, r(ram, 0x90))}"
		if op < 0xF0:
			count = lo
			dst = data[off + 1] | (data[off + 2] << 8)
			for i in range(count):
				w(ram, dst + i, data[off + 3 + i])
			off += 3 + count
			continue
		if op == 0xF0:
			return off + 1, "reselect", f"{pc:04X}: F0 reselect via $0584={r(ram, 0x0584):02X}"
		if op == 0xF1:
			w(ram, 0x36, r(ram, 0x36) & 0x7F)
			off += 1
			continue
		if op == 0xF2:
			zp, val, branch = data[off + 1], data[off + 2], data[off + 3]
			off = branch if r(ram, zp) == val else off + 4
			continue
		if op == 0xF3:
			loop = data[off + 1]
			w(ram, 0x3D, loop)
			off += 2
			continue
		if op == 0xF4:
			branch = data[off + 1]
			loop = (r(ram, 0x3D) - 1) & 0xFF
			w(ram, 0x3D, loop)
			off = branch if loop else off + 2
			continue
		off += 1
	return off, "limit", "dispatch limit"


def trace(prg: bytes, match: str, frames: int) -> list[str]:
	ram = copy_scheduler(match)
	matchup = MATCHUP[match]
	w(ram, 0x36, 0)
	w(ram, 0x37, 0x80)
	w(ram, 0x39, 1)
	w(ram, 0x90, 1)
	w(ram, 0x92, 0)
	selected, stream = select_action_set(ram, r(ram, 0x37))
	off = 0
	rng = 0x5D
	lines = [f"# v9 bank-0 frame VM trace: {match}", "", "```text", f"0000: select set={selected:02X} stream={stream:04X}"]
	for frame in range(frames):
		picked = try_select(ram)
		if picked is not None:
			_, selected, stream = picked
			off = 0
			lines.append(f"{frame:04d}: select set={selected:02X} stream={stream:04X} 36={r(ram,0x36):02X} 37={r(ram,0x37):02X} 584={r(ram,0x584):02X}")
		w(ram, 0x39, (r(ram, 0x39) - 1) & 0xFF)
		if r(ram, 0x39) == 0:
			off, kind, text = run_until_event(prg, matchup, ram, stream, off, rng)
			if kind == "reselect":
				selected, stream = select_action_set(ram, r(ram, 0x0584))
				off = 0
				lines.append(f"{frame:04d}: {text}; selected={selected:02X} stream={stream:04X}")
			else:
				lines.append(f"{frame:04d}: {text}  off={off:02X}  35={r(ram,0x35):02X} 36={r(ram,0x36):02X} 37={r(ram,0x37):02X} 39={r(ram,0x39):02X} 90={r(ram,0x90):02X} 580-587=" + " ".join(f"{r(ram,0x580+i):02X}" for i in range(8)))
		rng = next_rng(rng)
	lines.append("```")
	return lines


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	parser.add_argument("--match", choices=sorted(SCHED), default="glass")
	parser.add_argument("--frames", type=int, default=240)
	args = parser.parse_args()
	print("\n".join(trace(read_prg(args.rom), args.match, args.frames)))


if __name__ == "__main__":
	main()
