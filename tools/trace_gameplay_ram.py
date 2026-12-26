#!/usr/bin/env python3
"""Small documentation trace for v18 RAM-backed gameplay helpers.

This script does not emulate the C core.  It lists the RAM bytes that v18 treats
as gameplay authority so later ROM-trace tools have one place to compare against.
"""

FIELDS = [
	("clock", "0300-030E", "active flag, stop flag, minute/seconds/subframes"),
	("hearts", "0321-0328", "next/current heart digits and heart-loss/pink flags"),
	("stars", "0340-034A", "star capability, star count, get-star animation"),
	("mac_energy", "0390-0397", "Mac health init/current/next/bar/get-up"),
	("opponent_health", "0398-039E", "opponent health/current/bar/loss/damage/get-up"),
	("landed_punches", "03B1", "countable Mac landed punches"),
	("knockdowns", "03D0-03DF", "fight and per-round knockdown counters"),
	("last_hit", "03D2", "81 opponent hit last, 82 Mac hit last"),
	("score", "03E0-03F6", "score increment/current digits and sprite flags"),
]


def main():
	print("name,address,notes")
	for name, addr, notes in FIELDS:
		print(f"{name},{addr},{notes}")


if __name__ == "__main__":
	main()
