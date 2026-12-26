#!/usr/bin/env python3
"""Collect frame codes emitted by bank-2 $B196 pattern streams.

This is a bounded static walk of the generated bank-2 stream windows. It is
not a full 6502 emulator; it only reports frame-code bytes produced by 0N/2N
families and the normalized code seen by the modeled $C550 path after $C4E7
clears bit7.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

BANK_ID = 2
STREAM_LEN = 96
KNOWN_FRAME_CODES = {0x95, 0x96, 0x97, 0x98, 0x99}
MATCH_STREAMS = {
	0x00: ("Von Kaiser", [0x93AF, 0x93C1, 0x93C8, 0x93A8, 0x93B9]),
	0x10: ("Great Tiger", [0x952D, 0x93C8, 0x9548, 0x9542]),
}


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if len(data) < 16 or data[:4] != b"NES\x1a":
		raise SystemExit("ERROR: not an iNES ROM")
	trainer = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 16 * 1024
	return data[16 + trainer:16 + trainer + prg_size]


def bank_stream(prg: bytes, addr: int) -> bytes:
	if not (0x8000 <= addr < 0xA000):
		raise ValueError(f"bank-2 stream out of range: ${addr:04X}")
	base = BANK_ID * 0x2000 + (addr - 0x8000)
	return prg[base:base + STREAM_LEN]


def normalized_for_c550(raw_code: int) -> int:
	return raw_code & 0x7F if (raw_code & 0x80) != 0 else raw_code


def walk_stream(matchup: int, stream_addr: int, data: bytes, include_suspect: bool) -> list[dict[str, str]]:
	name = MATCH_STREAMS[matchup][0]
	rows: list[dict[str, str]] = []
	stack: list[int] = [0]
	seen: set[int] = set()
	while stack:
		off = stack.pop()
		if off in seen or off >= len(data):
			continue
		seen.add(off)
		op = data[off]
		if op == 0x00:
			continue
		lo = op & 0x0F
		hi = op >> 4

		def add(next_off: int) -> None:
			if 0 <= next_off < len(data):
				stack.append(next_off)

		if op < 0x80:
			if hi == 0:
				if off + 1 < len(data):
					raw = data[off + 1]
					if include_suspect or raw in KNOWN_FRAME_CODES:
						rows.append({
							"matchup": f"{matchup:02X}",
							"name": name,
							"stream": f"{stream_addr:04X}",
							"offset": f"{off:02X}",
							"family": "0N",
							"op": f"{op:02X}",
							"raw_code": f"{raw:02X}",
							"c550_code": f"{normalized_for_c550(raw):02X}",
						})
				add(off + 2)
				continue
			if hi == 1:
				if off + 1 < len(data):
					add(data[off + 1])
				add(off + 2)
				continue
			if hi == 2:
				for i in range(8):
					if off + 1 + i < len(data):
						raw = data[off + 1 + i]
						if include_suspect or raw in KNOWN_FRAME_CODES:
							rows.append({
								"matchup": f"{matchup:02X}",
								"name": name,
								"stream": f"{stream_addr:04X}",
								"offset": f"{off:02X}",
								"family": "2N",
								"op": f"{op:02X}",
								"raw_code": f"{raw:02X}",
								"c550_code": f"{normalized_for_c550(raw):02X}",
							})
				add(off + 9)
				continue
			add(off + 1)
			continue

		if op < 0x90:
			if lo == 0:
				add(off + 2)
			elif lo == 1:
				add(off + 3)
			else:
				add(off + 1)
			continue

		if op < 0xF0:
			add(off + 3 + lo)
			continue

		if op == 0xF0 or op == 0xF1:
			add(off + 1)
			continue
		if op == 0xF2:
			if off + 3 < len(data):
				add(data[off + 3])
			add(off + 4)
			continue
		if op == 0xF3:
			add(off + 2)
			continue
		if op == 0xF4:
			if off + 1 < len(data):
				add(data[off + 1])
			add(off + 2)
			continue
		add(off + 1)
	return rows


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument("rom", type=Path)
	ap.add_argument("--csv", action="store_true")
	ap.add_argument("--include-suspect", action="store_true")
	args = ap.parse_args()

	prg = read_prg(args.rom)
	rows: list[dict[str, str]] = []
	for matchup, (_name, streams) in MATCH_STREAMS.items():
		for stream_addr in streams:
			rows.extend(walk_stream(matchup, stream_addr, bank_stream(prg, stream_addr), args.include_suspect))

	fieldnames = ["matchup", "name", "stream", "offset", "family", "op", "raw_code", "c550_code"]
	if args.csv:
		w = csv.DictWriter(sys.stdout, fieldnames=fieldnames)
		w.writeheader()
		w.writerows(rows)
		return

	for row in rows:
		print(
			f"{row['name']:12s} stream=${row['stream']} off=${row['offset']} "
			f"{row['family']} op=${row['op']} raw=${row['raw_code']} -> c550=${row['c550_code']}"
		)
	print()
	for matchup, (name, _streams) in MATCH_STREAMS.items():
		codes = sorted({int(r["c550_code"], 16) for r in rows if r["matchup"] == f"{matchup:02X}"})
		print(f"{name:12s} normalized C550 codes: " + " ".join(f"${c:02X}" for c in codes))


if __name__ == "__main__":
	main()
