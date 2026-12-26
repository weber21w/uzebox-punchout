#!/usr/bin/env python3
"""Trace the v31 King Hippo window/contact policy.

This is a host-side mirror of the small C classifier. It does not need the ROM;
it documents the provisional mapping from normalized $B196 frame codes to Hippo
mouth/belly/attack windows.
"""

CODES = [0x95, 0x96, 0x97, 0x98, 0x99, 0x9A]

CLASS_NAMES = {
	1: "guarded",
	2: "mouth_open",
	3: "belly_open",
	4: "attack",
	5: "recover",
	6: "unknown",
}

ACTIONS = {
	0: "idle",
	1: "tell",
	4: "hook_left",
	9: "special",
}

FLAGS = {
	0x01: "can_be_hit",
	0x02: "can_hit_mac",
	0x04: "major_tell",
	0x08: "body_open",
	0x10: "head_open",
	0x20: "counter_star",
	0x40: "hippo_rule",
	0x80: "provisional",
}


def classify(code, belly_timer=0):
	norm = code & 0x7F
	if belly_timer:
		return (3, 2, 0, 0x40 | 0x80 | 0x01 | 0x08)
	if norm == 0x15:
		return (1, 1, 0, 0x40 | 0x80)
	if norm == 0x16:
		return (5, 1, 0, 0x40 | 0x80)
	if norm == 0x17:
		return (4, 1, 4, 0x40 | 0x80 | 0x02)
	if norm == 0x18:
		return (5, 1, 0, 0x40 | 0x80)
	if norm == 0x19:
		return (2, 1, 1, 0x40 | 0x80 | 0x01 | 0x10 | 0x04 | 0x20)
	if norm == 0x1A:
		return (4, 1, 9, 0x40 | 0x80 | 0x02)
	return (6, 1, 0, 0x40 | 0x80)


def flag_text(mask):
	parts = [name for bit, name in FLAGS.items() if mask & bit]
	return "|".join(parts) if parts else "none"


def main():
	print("code,norm,belly_timer,window,action,flags")
	for belly in (0, 45):
		for code in CODES:
			cls, _src, action, flags = classify(code, belly)
			print(f"{code:02X},{code & 0x7F:02X},{belly},{CLASS_NAMES.get(cls, 'unknown')},{ACTIONS.get(action, str(action))},{flag_text(flags)}")


if __name__ == "__main__":
	main()
