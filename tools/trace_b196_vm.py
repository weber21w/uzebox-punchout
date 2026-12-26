#!/usr/bin/env python3
"""Trace the v8 C-style $B196 pattern VM over generated bank-0 streams.

This mirrors the decoded fixed-bank handler families rather than the older
rough high-nibble model. It is still a trace aid, not a full NES emulator.
"""

from __future__ import annotations

import argparse
from pathlib import Path

STREAMS = {
	"9473": (0x9473, 96),
	"9496": (0x9496, 96),
	"949A": (0x949A, 96),
	"94B9": (0x94B9, 96),
	"9782": (0x9782, 96),
	"978F": (0x978F, 96),
	"9798": (0x9798, 96),
	"97A2": (0x97A2, 96),
	"97BC": (0x97BC, 96),
	"97CB": (0x97CB, 96),
}

MATCH_STREAMS = {
	"glass": ("9473", "949A", 0x00),
	"don1": ("9782", "9798", 0x10),
	"don2": ("97A2", "949A", 0x20),
}


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if data[:4] != b"NES\x1A":
		raise SystemExit("not an iNES ROM")
	return data[16:16 + data[4] * 0x4000]


def stream_bytes(prg: bytes, name: str) -> tuple[int, bytes]:
	addr, length = STREAMS[name]
	return addr, prg[addr - 0x8000:addr - 0x8000 + length]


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


def duration(v: int) -> int:
	return 256 if v == 0 else v


def branch_carry_set_from_aeab(mask: int, rng: int) -> bool:
	if mask == 0x0F:
		return True
	sample = rng & 0x0F
	if mask == sample:
		return False
	return mask > sample


def next_rng(v: int) -> int:
	v ^= (v << 3) & 0xFF
	v ^= v >> 5
	v ^= (v << 1) & 0xFF
	return v or 0x5D


def trace(prg: bytes, match: str, events: int, stream: str | None) -> list[str]:
	if stream is None:
		name0, name1, matchup = MATCH_STREAMS[match]
		streams = [stream_bytes(prg, name0), stream_bytes(prg, name1)]
	else:
		matchup = MATCH_STREAMS[match][2]
		streams = [stream_bytes(prg, stream), stream_bytes(prg, stream)]
	slot = 0
	off = 0
	frame_code = 0
	loop = 0
	ram = {0x36: 0x80, 0x39: 1, 0x90: 1, 0x92: 0, 0x3D: 0, 0x584: 0}
	rng = 0x5D
	lines = [f"# v8 $B196 handler-family trace: {match}", "", "```text"]
	emitted = 0
	guard = 0
	while emitted < events and guard < 768:
		guard += 1
		addr, data = streams[slot]
		if off >= len(data) or data[off] == 0:
			lines.append(f"{addr + off:04X}: end/00 -> restart stream")
			off = 0
			rng = next_rng(rng)
			continue
		op = data[off]
		lo = op & 0x0F
		hi = op >> 4
		pc = addr + off
		if op < 0x80 and hi == 0:
			code = data[off + 1]
			frame_code = code
			ram[0x39] = lo
			ram[0x90] = code
			ram[0x92] = 1
			lines.append(f"{pc:04X}: {op:02X} {code:02X} 0N_FRAME timer={duration(lo)} $90={code:02X} class={cls(matchup, code)}")
			off += 2
			emitted += 1
		elif op < 0x80 and hi == 1:
			branch = data[off + 1]
			take = branch_carry_set_from_aeab(lo, rng)
			lines.append(f"{pc:04X}: {op:02X} {branch:02X} 1N_BRANCH mask={lo:X} rng={rng:02X} {'take' if take else 'skip'}")
			off = branch if take else off + 2
		elif op < 0x80 and hi == 2:
			pick = data[off + 1 + (rng & 7)]
			frame_code = pick
			ram[0x39] = lo
			ram[0x90] = pick
			ram[0x92] = 1
			lines.append(f"{pc:04X}: {op:02X} 2N_RANDOM timer={duration(lo)} pick={pick:02X} class={cls(matchup, pick)}")
			off += 9
			emitted += 1
		elif op < 0x90:
			if lo == 0:
				timer = data[off + 1]
				ram[0x39] = timer
				lines.append(f"{pc:04X}: {op:02X} {timer:02X} 80_DELAY timer={duration(timer)} $90={frame_code:02X} class={cls(matchup, frame_code)}")
				off += 2
			elif lo == 1:
				a, b = data[off + 1], data[off + 2]
				timer = a if (rng & 0x80) else b
				ram[0x39] = timer
				lines.append(f"{pc:04X}: {op:02X} {a:02X} {b:02X} 81_RAND_DELAY rng={rng:02X} timer={duration(timer)} $90={frame_code:02X} class={cls(matchup, frame_code)}")
				off += 3
			else:
				timer = lo << 2
				ram[0x39] = timer
				lines.append(f"{pc:04X}: {op:02X} 8N_DELAY timer={timer} $90={frame_code:02X} class={cls(matchup, frame_code)}")
				off += 1
			emitted += 1
		elif op < 0xF0:
			count = lo
			dst = data[off + 1] | (data[off + 2] << 8)
			payload = data[off + 3:off + 3 + count]
			for i, value in enumerate(payload):
				ram[dst + i] = value
			lines.append(f"{pc:04X}: {op:02X} 9E_WRITE count={count} dst=${dst:04X} data=" + " ".join(f"{x:02X}" for x in payload))
			off += 3 + count
		elif op == 0xF0:
			lines.append(f"{pc:04X}: F0_RESELECT selector=${ram.get(0x584, 0):02X} ; trace restarts current modeled stream")
			off += 1
		elif op == 0xF1:
			ram[0x36] = ram.get(0x36, 0) & 0x7F
			lines.append(f"{pc:04X}: F1_UNLOCK $36={ram[0x36]:02X}")
			off += 1
		elif op == 0xF2:
			zp, val, branch = data[off + 1], data[off + 2], data[off + 3]
			take = ram.get(zp, 0) == val
			lines.append(f"{pc:04X}: F2_CMPBR ${zp:02X}=={val:02X} ram={ram.get(zp, 0):02X} {'take' if take else 'skip'}->{branch:02X}")
			off = branch if take else off + 4
		elif op == 0xF3:
			loop = data[off + 1]
			ram[0x3D] = loop
			lines.append(f"{pc:04X}: F3_LOOPSET $3D={loop:02X}")
			off += 2
		elif op == 0xF4:
			branch = data[off + 1]
			loop = (loop - 1) & 0xFF
			ram[0x3D] = loop
			lines.append(f"{pc:04X}: F4_LOOPBR $3D={loop:02X} {'take' if loop else 'skip'}->{branch:02X}")
			off = branch if loop else off + 2
		else:
			lines.append(f"{pc:04X}: {op:02X} UNKNOWN")
			off += 1
		rng = next_rng(rng)
	lines.append("```")
	return lines


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	parser.add_argument("--match", choices=sorted(MATCH_STREAMS), default="glass")
	parser.add_argument("--stream", choices=sorted(STREAMS), default=None)
	parser.add_argument("--events", type=int, default=48)
	args = parser.parse_args()
	prg = read_prg(args.rom)
	print("\n".join(trace(prg, args.match, args.events, args.stream)))


if __name__ == "__main__":
	main()
