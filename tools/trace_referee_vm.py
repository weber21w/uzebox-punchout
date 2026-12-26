#!/usr/bin/env python3
"""Trace the provisional v20 referee/getup rules.

This tool reproduces the archived v20 CSV. Use test_referee_decision.py for
the current rule and original ROM comparison.
"""

PO_COUNT_FRAMES = 55


def opponent_count(kd):
	if kd >= 3:
		return [(1, "TKO", "OPP_TKO_3KD", 0)]
	if kd == 1:
		target = 7
		health = 0x30
		rule = "OPP_KD_1"
	else:
		target = 9
		health = 0x20
		rule = "OPP_KD_2"
	rows = []
	for count in range(1, 11):
		result = "GETUP" if count >= target else "COUNT"
		rows.append((count, result, rule, health))
		if result == "GETUP":
			break
	return rows


def mac_count(kd, mash_frames):
	needed = min(14, 4 + kd * 2)
	energy = 0x30 if kd <= 1 else 0x20 if kd == 2 else 0x10
	meter = 0
	rows = []
	for count in range(1, 11):
		if count in mash_frames:
			meter += 1
		if count >= 4 and meter >= needed:
			rows.append((count, "GETUP", "MAC_MASH_GETUP", meter, needed, energy))
			break
		if count >= 10:
			rows.append((count, "KO", "MAC_COUNT_OUT", meter, needed, energy))
			break
		rows.append((count, "COUNT", "MAC_MASH_GETUP", meter, needed, energy))
	return rows


def decision(score, mac_kd, opp_kd):
	# Score is full score; C uses score / 10 internally because ones digit is 0.
	if opp_kd > mac_kd and (score // 10) >= 500:
		return "MAC_DECISION"
	return "OPP_DECISION"


def main():
	print("opponent knockdown traces")
	print("kd,count,result,rule,getup_health")
	for kd in (1, 2, 3):
		for count, result, rule, health in opponent_count(kd):
			print(f"{kd},{count},{result},{rule},{health:02X}")

	print()
	print("mac knockdown traces")
	print("kd,count,result,rule,meter,needed,getup_energy")
	for kd, mash in ((1, {1,2,3,4,5,6}), (2, {1,2,4,5,7,8,9,10}), (3, {1,2,3,4,5,6,7,8,9,10})):
		for row in mac_count(kd, mash):
			print(f"{kd},{row[0]},{row[1]},{row[2]},{row[3]},{row[4]},{row[5]:02X}")

	print()
	print("decision traces")
	print("score,mac_kd,opp_kd,result")
	for args in ((3000,0,0),(5000,0,1),(12000,2,1),(7000,1,2)):
		print(f"{args[0]},{args[1]},{args[2]},{decision(*args)}")


if __name__ == "__main__":
	main()
