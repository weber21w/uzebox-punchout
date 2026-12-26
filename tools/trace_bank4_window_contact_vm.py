#!/usr/bin/env python3
"""Trace the v35 bank-4 Soda/Macho provisional window/contact policy."""

SODA_CODES = [0x01, 0x02, 0x10, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x40, 0x41]
MACHO_CODES = [0x01, 0x02, 0x10, 0x15, 0x17, 0x18, 0x19, 0x1A, 0x1B, 0x40, 0x41]


def classify(name, code):
	if code == 0x01:
		return "idle", "idle/open", 0
	if code == 0x02 or code == 0x41:
		return "recover", "idle/open-head", 0
	if code == 0x10 or code == 0x40:
		return "tell", "tell/counter", 0
	if name == "soda":
		if code in (0x15, 0x16, 0x1A):
			return "attack", "hook", 6
		if code in (0x17, 0x18):
			return "heavy", "uppercut", 8
		if code == 0x19:
			return "special", "rush", 10
	else:
		if code in (0x15, 0x17):
			return "attack", "hook", 8
		if code == 0x18:
			return "heavy", "uppercut", 10
		if code in (0x19, 0x1A, 0x1B):
			return "spin", "special", 14
	return "unknown", "idle/open", 0


def main():
	print("opponent,code,class,action,mac_damage")
	for code in SODA_CODES:
		cls, act, dmg = classify("soda", code)
		print(f"Soda Popinski,{code:02X},{cls},{act},{dmg}")
	for code in MACHO_CODES:
		cls, act, dmg = classify("macho", code)
		print(f"Super Macho Man,{code:02X},{cls},{act},{dmg}")


if __name__ == "__main__":
	main()
