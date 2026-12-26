#!/usr/bin/env python3
"""
Host-side mirror for the provisional bank-3 window/contact VM.
This does not need the ROM; it documents the v34 C policy table.
"""

BULL_MATCHUPS = {
	0x00: "Bald Bull demo",
	0x20: "Bald Bull 2",
	0x30: "Bald Bull 1",
}
MATCHUPS = {
	0x00: "Bald Bull demo",
	0x10: "Mr. Sandman",
	0x20: "Bald Bull 2",
	0x30: "Bald Bull 1",
}

CODES = [0x01,0x02,0x10,0x12,0x15,0x16,0x17,0x18,0x19,0x1A,0x1B,0x1C,0x1D,0x1F,0x40,0x41]


def classify(matchup, code):
	bull = matchup in BULL_MATCHUPS
	if code == 0x01:
		return ("idle", "idle", "body-open")
	if code == 0x02:
		return ("recover", "idle", "body+head-open")
	if bull:
		if code in (0x10,0x12,0x40):
			return ("tell", "tell", "charge+counter")
		if code == 0x15:
			return ("attack", "hook-left", "hits-mac")
		if code == 0x16:
			return ("attack", "hook-right", "hits-mac")
		if code in (0x17,0x19):
			return ("heavy", "uppercut", "hits-mac")
		if code in (0x1A,0x1C):
			return ("charge", "special", "hits-mac+charge")
		if code == 0x41:
			return ("recover", "idle", "counter-recover")
		return ("unknown", "idle", "fallback")
	else:
		if code in (0x10,0x40):
			return ("tell", "tell", "major-tell")
		if code == 0x15:
			return ("attack", "jab-left", "hits-mac")
		if code == 0x16:
			return ("attack", "jab-right", "hits-mac")
		if code == 0x17:
			return ("attack", "hook-left", "hits-mac")
		if code == 0x18:
			return ("attack", "hook-right", "hits-mac")
		if code == 0x19:
			return ("heavy", "uppercut", "hits-mac")
		if code in (0x1A,0x1B,0x1C,0x1D):
			return ("heavy", "special", "heavy-flurry")
		if code in (0x1F,0x41):
			return ("recover", "idle", "recover")
		return ("unknown", "idle", "fallback")


def damage(matchup, klass, action):
	bull = matchup in BULL_MATCHUPS
	if bull:
		if klass == "charge" or action == "special": return 12
		if klass == "heavy" or action == "uppercut": return 8
		if action.startswith("hook"): return 6
		return 4
	else:
		if action == "uppercut": return 10
		if klass == "heavy" or action == "special": return 12
		if action.startswith("hook"): return 8
		if action.startswith("jab"): return 6
		return 4


def avoid(matchup, klass, action):
	bull = matchup in BULL_MATCHUPS
	if bull and (klass == "charge" or action == "special"):
		return "punch-counter-or-side-dodge"
	if (not bull) and action == "special":
		return "side-dodge"
	if klass == "heavy" or action == "uppercut":
		return "duck"
	return "base"


def main():
	print("matchup,code,class,action,flags,damage,avoid")
	for matchup, name in MATCHUPS.items():
		for code in CODES:
			klass, action, flags = classify(matchup, code)
			if klass == "unknown":
				continue
			print(f"{name},${code:02X},{klass},{action},{flags},{damage(matchup, klass, action)},{avoid(matchup, klass, action)}")


if __name__ == "__main__":
	main()
