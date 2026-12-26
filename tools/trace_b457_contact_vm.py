#!/usr/bin/env python3
"""Trace the translated $B457 contact VM Mac-hit path.

This does not need ROM data; it mirrors the fixed-bank downstream contact
routine used by PunchOutContactVM.c. v37 traces every centralized provisional
Mac-hit contact byte instead of only the old body-hit byte.
"""

CONTACT_BYTES = [
	("body", 0x20),
	("head", 0x10),
	("counter", 0x60),
	("star", 0x30),
]


def freeze_from_byte(value):
	v = (value & 0x30) >> 3
	out = v + (v >> 1)
	return 1 if out == 0 else out


def trace_contact(kind, contact_byte):
	ram = [0] * 0x800
	ram[0x00CF] = 1
	ram[0x00D5] = 0x80
	ram[0x00D7] = 0x80
	ram[0x00C1] = 0x99
	ram[0x03C1] = 0
	ram[0x03C3] = 1
	ram[0x03C4] = 1
	ram[0x05D2] = 1

	rows = []
	for frame in range(4):
		event = "idle"
		if ram[0x00CF] != 0 and ram[0x03C3] != 0:
			if ram[0x00D5] & 0x80:
				ram[0x00D5] &= 0x7F
			if ram[0x00D7] & 0x80:
				ram[0x00D7] &= 0x7F
			ram[0x03C3] = (ram[0x03C3] - 1) & 0xFF
			if ram[0x03C3] == 0:
				ram[0x0322] = freeze_from_byte(contact_byte)
				ram[0x0321] = 0
				ram[0x03C5] = (contact_byte >> 5) & 1
				ram[0x03CB] = (contact_byte >> 6) & 1
				ram[0x0036] = 0x02
				ram[0x03C1] = (ram[0x03C1] + 0x0A) & 0xFF
				ram[0x0070] = 0x48
				if ram[0x0060] == 0:
					ram[0x0061] = 0x48
					ram[0x0060] = 0x81
				event = f"write36_{kind}_contact"
			else:
				ram[0x0070] = 0x48 - ram[0x03C3] if ram[0x03C3] < 5 else 0x3A
				event = "wait"
		rows.append(
			f"{kind},{contact_byte:02X},{frame},{ram[0x00CF]:02X},{ram[0x00D5]:02X},{ram[0x00D7]:02X},"
			f"{ram[0x03C3]:02X},{ram[0x0036]:02X},{ram[0x0322]:02X},"
			f"{ram[0x03C5]:02X},{ram[0x03CB]:02X},{ram[0x0070]:02X},"
			f"{ram[0x0060]:02X},{ram[0x0061]:02X},{event}"
		)
	return rows


def main():
	print("kind,contact_byte,frame,cf,d5,d7,03c3,36,0322,03c5,03cb,70,60,61,event")
	for kind, contact_byte in CONTACT_BYTES:
		for row in trace_contact(kind, contact_byte):
			print(row)


if __name__ == "__main__":
	main()
