#!/usr/bin/env python3
"""Trace the contact-owned FX bridge for Mac hits and opponent hits.

Updated in v57: $60/$61/$70 are treated as one busy one-shot latch.
New FX requests no longer overwrite $70 while $60/$61 are pending.
"""

CONTACT_BYTES = {
	"body": 0x20,
	"head": 0x10,
	"counter": 0x60,
	"star": 0x30,
}

FX_NONE = 0
FX_MAC_HIT = 1
FX_OPPONENT_HIT = 2
FX_OTHER = 3


def contact_freeze(value):
	e0 = (value & 0x30) >> 3
	out = e0 + (e0 >> 1)
	return out if out != 0 else 1


def queue_fx(ram, code):
	if ram[0x0060] != 0:
		return
	ram[0x0070] = code
	ram[0x0061] = code
	ram[0x0060] = 0x81


def complete_b457(contact_byte):
	ram = [0] * 0x800
	ram[0x00CF] = 0x01
	ram[0x00D5] = 0x80
	ram[0x00D7] = 0x80
	ram[0x00C1] = 0x99
	ram[0x03C3] = 0x01
	ram[0x03C4] = 0x01
	ram[0x05D2] = 0x01

	# First modeled pass reaches $B489-$B4D1 for the armed contact state.
	ram[0x00D5] &= 0x7F
	ram[0x00D7] &= 0x7F
	ram[0x03C3] = (ram[0x03C3] - 1) & 0xFF
	ram[0x0322] = contact_freeze(contact_byte)
	ram[0x0321] = 0
	ram[0x03C5] = (contact_byte >> 5) & 1
	if ((contact_byte >> 6) & 1) != 0:
		ram[0x03CB] = 1
	ram[0x0036] = 0x02
	ram[0x03C1] = (ram[0x03C1] + 0x0A) & 0xFF
	queue_fx(ram, 0x48)
	return ram


def queue_opponent_interaction(kind):
	ram = [0] * 0x800
	if kind == "opponent_whiff":
		ram[0x0036] = 0x08
	elif kind == "opponent_hit":
		ram[0x0036] = 0x02
		queue_fx(ram, 0x49)
	else:
		raise ValueError(kind)
	ram[0x0037] = 0x00
	ram[0x0039] = 0x01
	ram[0x0090] = 0x01
	return ram


def consume_fx(ram):
	latch = ram[0x0060]
	code = ram[0x0061]
	if (latch & 0x80) == 0 or code == 0:
		return FX_NONE
	if code == 0x48:
		fx = FX_MAC_HIT
	elif code == 0x49:
		fx = FX_OPPONENT_HIT
	else:
		fx = FX_OTHER
	ram[0x0060] = 0
	ram[0x0061] = 0
	ram[0x0070] = 0
	return fx


def row(kind, ram, contact_byte=0):
	before_60 = ram[0x0060]
	before_61 = ram[0x0061]
	before_70 = ram[0x0070]
	fx = consume_fx(ram)
	print(f"{kind},{contact_byte:02X},{ram[0x0036]:02X},{ram[0x0322]:02X},{before_60:02X},{before_61:02X},{before_70:02X},{fx:02X},{ram[0x0060]:02X},{ram[0x0061]:02X},{ram[0x0070]:02X}")


def main():
	print("kind,contact_byte,write36,freeze_0322,before_60,before_61,before_70,fx,after_60,after_61,after_70")
	for kind, byte in CONTACT_BYTES.items():
		row(kind, complete_b457(byte), byte)
	row("opponent_whiff", queue_opponent_interaction("opponent_whiff"))
	row("opponent_hit", queue_opponent_interaction("opponent_hit"))


if __name__ == "__main__":
	main()
