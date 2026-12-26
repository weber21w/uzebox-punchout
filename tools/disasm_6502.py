#!/usr/bin/env python3
"""Small 6502 disassembler for local Punch-Out!! bank inspection.

Usage examples:
  python3 tools/disasm_6502.py rom.nes --bank 13 --addr A000 --count 128 --fixed
  python3 tools/disasm_6502.py rom.nes --bank 0 --addr 8AEF --count 128

For bank 0-12, addresses normally map to $8000-$9FFF. For fixed-bank work,
use --fixed to map 8 KB bank numbers to $A000/$C000/$E000 depending on bank.
"""

from __future__ import annotations

import argparse
from pathlib import Path

OPS = {
	0x00:("BRK","imp",1),0x01:("ORA","inx",2),0x05:("ORA","zp",2),0x06:("ASL","zp",2),0x08:("PHP","imp",1),0x09:("ORA","imm",2),0x0A:("ASL","acc",1),0x0D:("ORA","abs",3),0x0E:("ASL","abs",3),
	0x10:("BPL","rel",2),0x11:("ORA","iny",2),0x15:("ORA","zpx",2),0x16:("ASL","zpx",2),0x18:("CLC","imp",1),0x19:("ORA","aby",3),0x1D:("ORA","abx",3),0x1E:("ASL","abx",3),
	0x20:("JSR","abs",3),0x21:("AND","inx",2),0x24:("BIT","zp",2),0x25:("AND","zp",2),0x26:("ROL","zp",2),0x28:("PLP","imp",1),0x29:("AND","imm",2),0x2A:("ROL","acc",1),0x2C:("BIT","abs",3),0x2D:("AND","abs",3),0x2E:("ROL","abs",3),
	0x30:("BMI","rel",2),0x31:("AND","iny",2),0x35:("AND","zpx",2),0x36:("ROL","zpx",2),0x38:("SEC","imp",1),0x39:("AND","aby",3),0x3D:("AND","abx",3),0x3E:("ROL","abx",3),
	0x40:("RTI","imp",1),0x41:("EOR","inx",2),0x45:("EOR","zp",2),0x46:("LSR","zp",2),0x48:("PHA","imp",1),0x49:("EOR","imm",2),0x4A:("LSR","acc",1),0x4C:("JMP","abs",3),0x4D:("EOR","abs",3),0x4E:("LSR","abs",3),
	0x50:("BVC","rel",2),0x51:("EOR","iny",2),0x55:("EOR","zpx",2),0x56:("LSR","zpx",2),0x58:("CLI","imp",1),0x59:("EOR","aby",3),0x5D:("EOR","abx",3),0x5E:("LSR","abx",3),
	0x60:("RTS","imp",1),0x61:("ADC","inx",2),0x65:("ADC","zp",2),0x66:("ROR","zp",2),0x68:("PLA","imp",1),0x69:("ADC","imm",2),0x6A:("ROR","acc",1),0x6C:("JMP","ind",3),0x6D:("ADC","abs",3),0x6E:("ROR","abs",3),
	0x70:("BVS","rel",2),0x71:("ADC","iny",2),0x75:("ADC","zpx",2),0x76:("ROR","zpx",2),0x78:("SEI","imp",1),0x79:("ADC","aby",3),0x7D:("ADC","abx",3),0x7E:("ROR","abx",3),
	0x81:("STA","inx",2),0x84:("STY","zp",2),0x85:("STA","zp",2),0x86:("STX","zp",2),0x88:("DEY","imp",1),0x8A:("TXA","imp",1),0x8C:("STY","abs",3),0x8D:("STA","abs",3),0x8E:("STX","abs",3),
	0x90:("BCC","rel",2),0x91:("STA","iny",2),0x94:("STY","zpx",2),0x95:("STA","zpx",2),0x96:("STX","zpy",2),0x98:("TYA","imp",1),0x99:("STA","aby",3),0x9A:("TXS","imp",1),0x9D:("STA","abx",3),
	0xA0:("LDY","imm",2),0xA1:("LDA","inx",2),0xA2:("LDX","imm",2),0xA4:("LDY","zp",2),0xA5:("LDA","zp",2),0xA6:("LDX","zp",2),0xA8:("TAY","imp",1),0xA9:("LDA","imm",2),0xAA:("TAX","imp",1),0xAC:("LDY","abs",3),0xAD:("LDA","abs",3),0xAE:("LDX","abs",3),
	0xB0:("BCS","rel",2),0xB1:("LDA","iny",2),0xB4:("LDY","zpx",2),0xB5:("LDA","zpx",2),0xB6:("LDX","zpy",2),0xB8:("CLV","imp",1),0xB9:("LDA","aby",3),0xBA:("TSX","imp",1),0xBC:("LDY","abx",3),0xBD:("LDA","abx",3),0xBE:("LDX","aby",3),
	0xC0:("CPY","imm",2),0xC1:("CMP","inx",2),0xC4:("CPY","zp",2),0xC5:("CMP","zp",2),0xC6:("DEC","zp",2),0xC8:("INY","imp",1),0xC9:("CMP","imm",2),0xCA:("DEX","imp",1),0xCC:("CPY","abs",3),0xCD:("CMP","abs",3),0xCE:("DEC","abs",3),
	0xD0:("BNE","rel",2),0xD1:("CMP","iny",2),0xD5:("CMP","zpx",2),0xD6:("DEC","zpx",2),0xD8:("CLD","imp",1),0xD9:("CMP","aby",3),0xDD:("CMP","abx",3),0xDE:("DEC","abx",3),
	0xE0:("CPX","imm",2),0xE1:("SBC","inx",2),0xE4:("CPX","zp",2),0xE5:("SBC","zp",2),0xE6:("INC","zp",2),0xE8:("INX","imp",1),0xE9:("SBC","imm",2),0xEA:("NOP","imp",1),0xEC:("CPX","abs",3),0xED:("SBC","abs",3),0xEE:("INC","abs",3),
	0xF0:("BEQ","rel",2),0xF1:("SBC","iny",2),0xF5:("SBC","zpx",2),0xF6:("INC","zpx",2),0xF8:("SED","imp",1),0xF9:("SBC","aby",3),0xFD:("SBC","abx",3),0xFE:("INC","abx",3),
}


def read_prg(path: Path) -> bytes:
	data = path.read_bytes()
	if len(data) < 16 or data[:4] != b"NES\x1a":
		raise SystemExit("ERROR: not an iNES ROM")
	trainer_size = 512 if (data[6] & 0x04) else 0
	prg_size = data[4] * 16 * 1024
	return data[16 + trainer_size:16 + trainer_size + prg_size]


def fmt_operand(mode: str, data: bytes, pc: int) -> str:
	if mode == "imp":
		return ""
	if mode == "acc":
		return "A"
	if mode == "imm":
		return f"#$%02X" % data[0]
	if mode == "zp":
		return f"$%02X" % data[0]
	if mode == "zpx":
		return f"$%02X,X" % data[0]
	if mode == "zpy":
		return f"$%02X,Y" % data[0]
	if mode == "abs":
		return f"$%04X" % (data[0] | (data[1] << 8))
	if mode == "abx":
		return f"$%04X,X" % (data[0] | (data[1] << 8))
	if mode == "aby":
		return f"$%04X,Y" % (data[0] | (data[1] << 8))
	if mode == "ind":
		return f"($%04X)" % (data[0] | (data[1] << 8))
	if mode == "inx":
		return f"($%02X,X)" % data[0]
	if mode == "iny":
		return f"($%02X),Y" % data[0]
	if mode == "rel":
		off = data[0]
		if off >= 0x80:
			off -= 0x100
		return f"$%04X" % ((pc + 2 + off) & 0xFFFF)
	return ""


def bank_base(bank: int, fixed: bool) -> int:
	if not fixed:
		return 0x8000
	if bank == 13:
		return 0xA000
	if bank == 14:
		return 0xC000
	if bank == 15:
		return 0xE000
	return 0x8000


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	parser.add_argument("--bank", type=int, required=True, help="8 KB PRG bank number")
	parser.add_argument("--addr", type=lambda x: int(x, 16), required=True, help="CPU address, hex")
	parser.add_argument("--count", type=int, default=128, help="bytes to decode")
	parser.add_argument("--fixed", action="store_true", help="map bank 13/14/15 as fixed $A000/$C000/$E000")
	args = parser.parse_args()

	prg = read_prg(args.rom)
	bank = prg[args.bank * 8192:(args.bank + 1) * 8192]
	base = bank_base(args.bank, args.fixed)
	pc = args.addr
	end = pc + args.count

	while pc < end:
		off = pc - base
		if off < 0 or off >= len(bank):
			raise SystemExit(f"ERROR: address ${pc:04X} is outside bank {args.bank} base ${base:04X}")
		op = bank[off]
		mn, mode, size = OPS.get(op, (f".db ${op:02X}", "imp", 1))
		raw = bank[off:off + size]
		operand = fmt_operand(mode, raw[1:], pc)
		bytes_text = " ".join(f"{b:02X}" for b in raw).ljust(8)
		print(f"{pc:04X}: {bytes_text} {mn:<4} {operand}")
		pc += size


if __name__ == "__main__":
	main()
