#!/usr/bin/env python3
"""Find ROM write sites that mutate bank-0 opponent scheduler/control bytes.

This is a static scanner, not a control-flow proof. It searches PRG for direct
writes/modifies to $35/$36/$37/$39/$3A/$3B/$3C/$3D/$90/$92 and $0500-$058D.
It is useful for deciding which fixed-bank/sub-bank routines to translate next.
"""
from __future__ import annotations

import argparse
from pathlib import Path

ZP_TARGETS = {0x35,0x36,0x37,0x39,0x3A,0x3B,0x3C,0x3D,0x90,0x92}
ABS_TARGETS = set(range(0x0500,0x058E))

OPS_ZP = {
	0x84:("STY", "zp"), 0x85:("STA", "zp"), 0x86:("STX", "zp"),
	0x94:("STY", "zpx"), 0x95:("STA", "zpx"), 0x96:("STX", "zpy"),
	0x06:("ASL", "zp"), 0x26:("ROL", "zp"), 0x46:("LSR", "zp"), 0x66:("ROR", "zp"),
	0xC6:("DEC", "zp"), 0xE6:("INC", "zp"),
}

OPS_ABS = {
	0x8C:("STY", "abs"), 0x8D:("STA", "abs"), 0x8E:("STX", "abs"),
	0x99:("STA", "absy"), 0x9D:("STA", "absx"),
	0xCE:("DEC", "abs"), 0xEE:("INC", "abs"),
}

KNOWN = {
	0x1ABCA:"fight init clears $36",
	0x1ABD6:"fight init requests initial selector through $37=$80",
	0x1B084:"$B069 profile command writes $37 from script byte",
	0x1B13B:"$B139 stores selected action-set id in $35",
	0x1B15C:"$B139 clears $37 after selection",
	0x1B15F:"$B139 clears/sets $39 for selected stream",
	0x1B164:"$B139 copies scheduler row next-selector into $0584",
	0x1B16A:"$B139 copies scheduler row control byte into $0580/$0581",
	0x1B175:"$B139 copies scheduler row packed flags into $0582/$0583",
	0x1B188:"$B139 copies rest of scheduler row into $0585+Y",
	0x1B193:"$B139 locks $36 with bit 7 after selection",
	0x1B1A3:"$B196 pre-dispatch increments wrapped timer",
	0x1B1C7:"$B196 0N/2N frame-code handler writes $90",
	0x1B1CB:"$B196 0N/2N frame-code handler writes $92=1",
	0x1B250:"$B196 F1 unlock clears bit 7 of $36",
	0x1B254:"$B196 F1 unlock writes unlocked $36",
	0x1B26E:"$B196 F3 loop-set writes $3D",
	0x1B273:"$B196 F4 loop decrements $3D",
	0x1B4D1:"contact/control routine forces $36=$02, selecting action-set $07",
}

def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if data[:4] != b"NES\x1a":
		raise SystemExit("not an iNES ROM")
	trainer = 512 if data[6] & 4 else 0
	prg_size = data[4] * 16384
	return data[16 + trainer:16 + trainer + prg_size]

def cpu_addr_for(prg_off: int) -> int:
	bank = prg_off // 0x2000
	off = prg_off & 0x1FFF
	if bank >= 13:
		return 0xA000 + (bank - 13) * 0x2000 + off
	return 0x8000 + off

def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument("rom", type=Path)
	ap.add_argument("--markdown", action="store_true")
	args = ap.parse_args()
	prg = read_prg(args.rom)
	rows = []
	for i, op in enumerate(prg[:-2]):
		if op in OPS_ZP and prg[i + 1] in ZP_TARGETS:
			mn, mode = OPS_ZP[op]
			rows.append((i, i // 0x2000, cpu_addr_for(i), mn, mode, f"${prg[i + 1]:02X}", KNOWN.get(i, "")))
		elif op in OPS_ABS:
			addr = prg[i + 1] | (prg[i + 2] << 8)
			if addr in ABS_TARGETS:
				mn, mode = OPS_ABS[op]
				rows.append((i, i // 0x2000, cpu_addr_for(i), mn, mode, f"${addr:04X}", KNOWN.get(i, "")))
	if args.markdown:
		print("# Bank-0/control write-site scan")
		print()
		print("Static scan for direct writes/modifies to `$35/$36/$37/$39/$3A/$3B/$3C/$3D/$90/$92` and `$0500-$058D`.")
		print()
		print("| PRG off | bank | CPU | op | target | note |")
		print("|---:|---:|---:|---|---|---|")
		for off, bank, cpu, mn, mode, target, note in rows:
			if bank >= 13 or note:
				print(f"| `${off:05X}` | `{bank:02X}` | `${cpu:04X}` | `{mn} {mode}` | `{target}` | {note} |")
	else:
		for off, bank, cpu, mn, mode, target, note in rows:
			print(f"{off:05X} bank{bank:02X} ${cpu:04X} {mn:<3} {mode:<4} {target:<5} {note}")

if __name__ == "__main__":
	main()
