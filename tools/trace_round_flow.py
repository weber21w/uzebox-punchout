#!/usr/bin/env python3
"""Trace the v19 RAM-backed round/knockdown flow model.

This is a scaffold trace. It does not read the ROM and it is not a claim of
exact Punch-Out referee timing. It mirrors PunchOutRoundFlow.c so behavior can
be reviewed without building the Uzebox target.
"""

import csv
import sys

COUNT_FRAMES = 55
BETWEEN_ROUND_FRAMES = 180

PHASE_FIGHT = 0
PHASE_OPPONENT_COUNT = 1
PHASE_MAC_COUNT = 2
PHASE_BETWEEN_ROUNDS = 3
PHASE_FIGHT_OVER = 4

RESULT_NONE = 0
RESULT_CLOCK_EXPIRED = 1
RESULT_NEXT_ROUND = 2
RESULT_OPPONENT_GETUP = 3
RESULT_MAC_GETUP = 4
RESULT_OPPONENT_TKO = 5
RESULT_MAC_KO = 6
RESULT_DECISION = 7


def tick_clock(minute, second, frame):
	if minute == 0 and second == 0 and frame == 0:
		return minute, second, frame, True
	if frame:
		frame -= 1
	else:
		frame = 59
		if second:
			second -= 1
		else:
			second = 59
			if minute:
				minute -= 1
	return minute, second, frame, minute == 0 and second == 0 and frame == 0


def run_scenario(name, frames, event_frame=None, event_kind=None, mac_getup_press_frame=None):
	phase = PHASE_FIGHT
	result = RESULT_NONE
	winner = 0
	round_no = 1
	count = 0
	timer = 0
	minute, second, sub = 3, 0, 0
	opp_kd = 0
	mac_kd = 0

	rows = []
	for frame in range(frames):
		result = RESULT_NONE
		if event_frame == frame and event_kind == "opp_kd":
			opp_kd += 1
			phase = PHASE_OPPONENT_COUNT
			count = 1
			timer = COUNT_FRAMES
		elif event_frame == frame and event_kind == "mac_kd":
			mac_kd += 1
			phase = PHASE_MAC_COUNT
			count = 1
			timer = COUNT_FRAMES

		if phase == PHASE_FIGHT:
			minute, second, sub, expired = tick_clock(minute, second, sub)
			if expired:
				phase = PHASE_BETWEEN_ROUNDS
				timer = BETWEEN_ROUND_FRAMES
				result = RESULT_CLOCK_EXPIRED
		elif phase == PHASE_OPPONENT_COUNT:
			if timer:
				timer -= 1
			else:
				timer = COUNT_FRAMES
				if count < 10:
					count += 1
				if opp_kd >= 3:
					phase = PHASE_FIGHT_OVER
					winner = 1
					result = RESULT_OPPONENT_TKO
				elif count >= 8:
					phase = PHASE_FIGHT
					count = 0
					timer = 0
					result = RESULT_OPPONENT_GETUP
		elif phase == PHASE_MAC_COUNT:
			if mac_getup_press_frame is not None and frame >= mac_getup_press_frame and count >= 4:
				phase = PHASE_FIGHT
				count = 0
				timer = 0
				result = RESULT_MAC_GETUP
			elif timer:
				timer -= 1
			else:
				timer = COUNT_FRAMES
				if count < 10:
					count += 1
				if count >= 10:
					phase = PHASE_FIGHT_OVER
					winner = 2
					result = RESULT_MAC_KO
		elif phase == PHASE_BETWEEN_ROUNDS:
			if timer:
				timer -= 1
			else:
				if round_no >= 3:
					phase = PHASE_FIGHT_OVER
					winner = 3
					result = RESULT_DECISION
				else:
					round_no += 1
					minute, second, sub = 3, 0, 0
					phase = PHASE_FIGHT
					result = RESULT_NEXT_ROUND

		if result or frame % 30 == 0:
			rows.append({
				"scenario": name,
				"frame": frame,
				"round": round_no,
				"clock": f"{minute}:{second:02d}.{sub:02d}",
				"phase": phase,
				"result": result,
				"count": count,
				"timer": timer,
				"winner": winner,
				"opp_kd": opp_kd,
				"mac_kd": mac_kd,
			})
	return rows


def main():
	rows = []
	rows += run_scenario("opponent_getup", 520, event_frame=30, event_kind="opp_kd")
	rows += run_scenario("mac_getup", 360, event_frame=30, event_kind="mac_kd", mac_getup_press_frame=230)
	rows += run_scenario("round_expire", 11050)

	writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0].keys()))
	writer.writeheader()
	writer.writerows(rows)


if __name__ == "__main__":
	main()
