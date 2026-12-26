#!/usr/bin/env python3
"""Trace the v22 reward VM rules.

This mirrors the intentionally isolated reward/scoring scaffold. It is not a ROM
claim yet; it documents the current C behavior so later exact routines can
replace it cleanly.
"""

import csv
import sys

MAX_STARS = 3

EVENT_NORMAL_PUNCH_START = 1
EVENT_STAR_PUNCH_START = 2
EVENT_MAC_BODY_HIT = 3
EVENT_MAC_HEAD_HIT = 4
EVENT_MAC_COUNTER_HIT = 5
EVENT_MAC_STAR_HIT = 6
EVENT_OPPONENT_HIT_MAC = 7

RESULT_OK = 1
RESULT_NO_HEARTS = 2
RESULT_NO_STARS = 3
RESULT_STAR_AWARDED = 4
RESULT_HEALTH_ZERO = 5

FLAG_STAR_AWARDED = 0x01
FLAG_HEART_SPENT = 0x02
FLAG_STAR_SPENT = 0x04
FLAG_HEALTH_ZERO = 0x80


def dec_hearts(state):
	if state["hearts"] == 0:
		return EVENT_NORMAL_PUNCH_START, RESULT_NO_HEARTS, 0, 0, 0
	state["hearts"] -= 1
	return EVENT_NORMAL_PUNCH_START, RESULT_OK, 0, 0, FLAG_HEART_SPENT


def spend_star(state):
	if state["stars"] == 0:
		return EVENT_STAR_PUNCH_START, RESULT_NO_STARS, 0, 0, 0
	state["stars"] -= 1
	return EVENT_STAR_PUNCH_START, RESULT_OK, 0, 0, FLAG_STAR_SPENT


def mac_hit(state, kind):
	damage = 1
	score = 100
	event = EVENT_MAC_BODY_HIT
	result = RESULT_OK
	flags = 0
	if kind == "head":
		event = EVENT_MAC_HEAD_HIT
	elif kind == "counter":
		damage = 2
		score = 200
		event = EVENT_MAC_COUNTER_HIT
	elif kind == "star":
		damage = 8
		score = 500
		event = EVENT_MAC_STAR_HIT
	state["opp_health"] = max(0, state["opp_health"] - damage)
	if state["opp_health"]:
		state["landed"] += 1
	state["score"] += score
	if kind == "counter" and state["star_threshold"] != 0xFF and state["landed"] >= state["star_threshold"]:
		state["stars"] = min(MAX_STARS, state["stars"] + 1)
		flags |= FLAG_STAR_AWARDED
		result = RESULT_STAR_AWARDED
	if state["opp_health"] == 0:
		flags |= FLAG_HEALTH_ZERO
		result = RESULT_HEALTH_ZERO
	return event, result, damage, score, flags


def opponent_hit(state, damage=4):
	state["mac_energy"] = max(0, state["mac_energy"] - damage)
	flags = FLAG_HEALTH_ZERO if state["mac_energy"] == 0 else 0
	return EVENT_OPPONENT_HIT_MAC, RESULT_HEALTH_ZERO if flags else RESULT_OK, damage, 0, flags


def main():
	state = {
		"hearts": 20,
		"stars": 0,
		"opp_health": 96,
		"mac_energy": 96,
		"landed": 19,
		"star_threshold": 20,
		"score": 0,
	}
	script = [
		("normal_punch_start", dec_hearts),
		("body_hit", lambda s: mac_hit(s, "body")),
		("normal_punch_start", dec_hearts),
		("counter_hit_threshold", lambda s: mac_hit(s, "counter")),
		("star_punch_start", spend_star),
		("star_hit", lambda s: mac_hit(s, "star")),
		("opponent_hit_mac", opponent_hit),
	]
	rows = []
	for frame, (name, fn) in enumerate(script):
		event, result, damage, score, flags = fn(state)
		rows.append({
			"step": frame,
			"name": name,
			"event": event,
			"result": result,
			"damage": damage,
			"score_add": score,
			"flags": f"{flags:02X}",
			"hearts": state["hearts"],
			"stars": state["stars"],
			"landed": state["landed"],
			"threshold": f"{state['star_threshold']:02X}",
			"mac_energy": state["mac_energy"],
			"opp_health": state["opp_health"],
			"score": state["score"],
		})
	writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0].keys()))
	writer.writeheader()
	writer.writerows(rows)


if __name__ == "__main__":
	main()
