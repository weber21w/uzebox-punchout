#!/usr/bin/env python3
"""Decode the first layer of bank-0 pattern streams selected through $0500.

This is intentionally a readable structural trace, not a full emulator. It first
runs the exact `$B069` profile loader enough to populate the initial `$0500`
scheduler slots, then decodes the stream pointers that `$B139/$B196` consume.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import trace_bank0_profile_vm as profile_vm

BANK0_MATCHES = profile_vm.BANK0_MATCHES


def read_prg(path: Path) -> bytes:
	return profile_vm.read_prg(path)


def rb(bank: bytes, addr: int) -> int:
	return profile_vm.read_bank(bank, addr)


def rw(bank: bytes, addr: int) -> int:
	return rb(bank, addr) | (rb(bank, addr + 1) << 8)


def setup_0500(bank: bytes, profile: int, steps: int = 8) -> bytearray:
	script = rw(bank, profile + 0x48)
	table = rw(bank, profile + 0x4A)
	vm = profile_vm.ProfileVM(bank=bank, script=script, table=table)
	vm.ram[0x0311] = 0xC0
	for i in range(steps):
		ev = vm.run_step(i)
		if ev.result == "wait":
			break
	return vm.ram


def decode_one(bank: bytes, addr: int, pc_off: int) -> tuple[str, int]:
	op = rb(bank, addr + pc_off)
	lo = op & 0x0F
	hi = op >> 4
	used = 1
	if op < 0x80:
		if hi == 0:
			v = rb(bank, addr + pc_off + 1)
			return f"{op:02X} set subdelay=$39:{lo:02X}, frame_delay=$90:{v:02X}", 2
		if hi == 1:
			ptr = rb(bank, addr + pc_off + 1)
			return f"{op:02X} conditional mask={lo:01X}, branch/skip target=${ptr:02X}", 2
		if hi == 2:
			vals = [rb(bank, addr + pc_off + 1 + i) for i in range(8)]
			return f"{op:02X} random-pick mask={lo:01X}, values=" + " ".join(f"{v:02X}" for v in vals), 9
		return f"{op:02X} low command high={hi:X} low={lo:X}", used
	if op < 0x90:
		if lo == 0:
			v = rb(bank, addr + pc_off + 1)
			return f"{op:02X} set frame_delay from next byte {v:02X}", 2
		if lo == 1:
			v0 = rb(bank, addr + pc_off + 1)
			v1 = rb(bank, addr + pc_off + 2)
			return f"{op:02X} random-gated delay/select bytes {v0:02X} {v1:02X}", 3
		return f"{op:02X} set frame_delay=$39 from low*4 => {lo * 4:02X}", 1
	if op < 0xF0:
		count = lo
		dst = rw(bank, addr + pc_off + 1)
		data = [rb(bank, addr + pc_off + 3 + i) for i in range(count)]
		return f"{op:02X} write {count} byte(s) to ${dst:04X}: " + " ".join(f"{v:02X}" for v in data), 3 + count
	if op == 0xF0:
		return "F0 reselect pattern set through $B139 using $0584", 1
	if op == 0xF1:
		return "F1 clear $36 bit7 and continue", 1
	if op == 0xF2:
		zp = rb(bank, addr + pc_off + 1)
		value = rb(bank, addr + pc_off + 2)
		return f"F2 compare RAM[${zp:02X}] with ${value:02X}, branch/skip", 3
	if op == 0xF3:
		v = rb(bank, addr + pc_off + 1)
		return f"F3 set loop counter $3D={v:02X}", 2
	if op == 0xF4:
		v = rb(bank, addr + pc_off + 1)
		return f"F4 loop countdown/branch parameter {v:02X}", 2
	return f"{op:02X} high special low={lo:X}", 1


def emit_match(bank: bytes, name: str, profile: int, slots: int, commands: int) -> list[str]:
	ram = setup_0500(bank, profile)
	lines = [f"## {name}", "", "Initial `$0500` pointer slots after `$B069` setup:", "", "```text"]
	for slot in range(slots):
		ptr = ram[0x0500 + slot * 2] | (ram[0x0501 + slot * 2] << 8)
		lines.append(f"slot {slot}: ${ptr:04X}")
	lines.extend(["```", ""])
	for slot in range(slots):
		ptr = ram[0x0500 + slot * 2] | (ram[0x0501 + slot * 2] << 8)
		if ptr < 0x8000 or ptr > 0x9FFF:
			continue
		lines.append(f"### slot {slot} stream ${ptr:04X}")
		lines.append("")
		lines.append("```text")
		off = 0
		for _ in range(commands):
			text, used = decode_one(bank, ptr, off)
			lines.append(f"{ptr + off:04X}: {text}")
			off += max(used, 1)
			if rb(bank, ptr + off) == 0:
				lines.append(f"{ptr + off:04X}: 00 end/stop")
				break
		lines.append("```")
		lines.append("")
	return lines


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	parser.add_argument("--slots", type=int, default=4)
	parser.add_argument("--commands", type=int, default=18)
	args = parser.parse_args()
	prg = read_prg(args.rom)
	bank = prg[:8192]
	lines = ["# Bank-0 pattern stream trace", "", "This traces the stream layer consumed by the fixed-bank `$B196` interpreter after `$B069` has populated `$0500`.", ""]
	for name, profile in BANK0_MATCHES:
		lines.extend(emit_match(bank, name, profile, args.slots, args.commands))
	print("\n".join(lines))


if __name__ == "__main__":
	main()
