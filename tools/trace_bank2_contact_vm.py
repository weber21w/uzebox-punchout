#!/usr/bin/env python3
"""Trace the v29 bank-2 contact-rule layer.

This is a host-side mirror of the provisional C rules in PunchOutBank2ContactVM.
It does not read copyrighted ROM data; it only documents the current C scaffold policy.
"""

BODY_BANK_2 = 0x02
MATCHUP_KAISER = 0x00
MATCHUP_TIGER = 0x10

WINDOW_IDLE = 1
WINDOW_TELL = 2
WINDOW_ATTACK = 3
WINDOW_RECOVER = 4
WINDOW_SPECIAL = 5

MAC_NEUTRAL = 0
MAC_DODGE_LEFT = 1
MAC_DODGE_RIGHT = 2
MAC_DUCK = 3

OPP_JAB_LEFT = 2
OPP_JAB_RIGHT = 3
OPP_HOOK_LEFT = 4
OPP_HOOK_RIGHT = 5
OPP_UPPERCUT = 6
OPP_SPECIAL = 9

SIDE_SPECIAL = 0x02
SIDE_COUNTER = 0x08


def active(body_bank, matchup):
	return body_bank == BODY_BANK_2 and matchup in (MATCHUP_KAISER, MATCHUP_TIGER)


def compute_avoids(body_bank, matchup, window_class, side_effects, opponent_action, mac_action, base_avoids):
	avoids = base_avoids
	avoid_rule = 0
	flags = 0
	if not active(body_bank, matchup):
		return avoids, avoid_rule, flags
	flags |= 0x81
	if matchup == MATCHUP_TIGER and (window_class == WINDOW_SPECIAL or opponent_action == OPP_SPECIAL or (side_effects & SIDE_SPECIAL)):
		avoids = 1 if mac_action in (MAC_DODGE_LEFT, MAC_DODGE_RIGHT) else 0
		avoid_rule = 1
		flags |= 0x0A
	elif opponent_action == OPP_UPPERCUT:
		avoids = 1 if mac_action == MAC_DUCK else 0
		avoid_rule = 2
		flags |= 0x08
	return avoids, avoid_rule, flags


def compute_damage(body_bank, matchup, window_class, side_effects, opponent_action, base_damage=4):
	damage = base_damage
	flags = 0
	if not active(body_bank, matchup):
		return damage, flags
	flags |= 0x81
	if matchup == MATCHUP_KAISER:
		if opponent_action in (OPP_JAB_LEFT, OPP_JAB_RIGHT):
			damage = 3
		elif opponent_action in (OPP_HOOK_LEFT, OPP_HOOK_RIGHT):
			damage = 5
	elif matchup == MATCHUP_TIGER:
		if window_class == WINDOW_SPECIAL or opponent_action == OPP_SPECIAL or (side_effects & SIDE_SPECIAL):
			damage = 8
		elif opponent_action in (OPP_JAB_LEFT, OPP_JAB_RIGHT):
			damage = 4
		elif opponent_action in (OPP_HOOK_LEFT, OPP_HOOK_RIGHT):
			damage = 6
	if damage != base_damage:
		flags |= 0x04
	return damage, flags


def main():
	cases = [
		("kaiser_jab", MATCHUP_KAISER, WINDOW_ATTACK, 0, OPP_JAB_LEFT),
		("kaiser_hook", MATCHUP_KAISER, WINDOW_ATTACK, 0, OPP_HOOK_RIGHT),
		("tiger_jab", MATCHUP_TIGER, WINDOW_ATTACK, 0, OPP_JAB_LEFT),
		("tiger_hook", MATCHUP_TIGER, WINDOW_ATTACK, 0, OPP_HOOK_RIGHT),
		("tiger_special", MATCHUP_TIGER, WINDOW_SPECIAL, SIDE_SPECIAL, OPP_SPECIAL),
		("bank2_uppercut", MATCHUP_TIGER, WINDOW_ATTACK, 0, OPP_UPPERCUT),
	]
	mac_cases = [
		("neutral", MAC_NEUTRAL, 0),
		("dodge_left", MAC_DODGE_LEFT, 1),
		("dodge_right", MAC_DODGE_RIGHT, 1),
		("duck", MAC_DUCK, 0),
	]
	print("case,matchup,window,side,opp_action,mac_action,base_avoids,final_avoids,avoid_rule,damage,flags")
	for name, matchup, window, side, opp_action in cases:
		for mac_name, mac_action, base_avoids in mac_cases:
			avoids, avoid_rule, aflags = compute_avoids(BODY_BANK_2, matchup, window, side, opp_action, mac_action, base_avoids)
			damage, dflags = compute_damage(BODY_BANK_2, matchup, window, side, opp_action)
			print(f"{name},{matchup:02X},{window:02X},{side:02X},{opp_action:02X},{mac_name},{base_avoids},{avoids},{avoid_rule:02X},{damage},{(aflags|dflags):02X}")


if __name__ == "__main__":
	main()
