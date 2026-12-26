#!/usr/bin/env python3
"""Small standalone trace for the v23 Mac-action VM policy.

This does not execute the C directly.  It mirrors the intentionally narrow
v23 policy so changes to input priority/timers are easy to inspect in CSV.
"""

PO_INPUT_A = 0x80
PO_INPUT_B = 0x40
PO_INPUT_START = 0x10
PO_INPUT_UP = 0x08
PO_INPUT_DOWN = 0x04
PO_INPUT_LEFT = 0x02
PO_INPUT_RIGHT = 0x01

NEUTRAL = 0
DODGE_LEFT = 1
DODGE_RIGHT = 2
DUCK = 3
LEFT_BODY = 5
RIGHT_BODY = 6
LEFT_HEAD = 7
RIGHT_HEAD = 8
STAR_PUNCH = 9

RESULT_NONE = 0
RESULT_STARTED = 1
RESULT_BUSY = 2
RESULT_LOCKED = 3
RESULT_NO_HEARTS = 4
RESULT_NO_STARS = 5
RESULT_TICK = 6
RESULT_ENDED = 7

WINDOW_NONE = 0
WINDOW_BODY = 1
WINDOW_HEAD = 2
WINDOW_STAR = 3


def active_window(action, timer):
	if action in (LEFT_BODY, RIGHT_BODY, LEFT_HEAD, RIGHT_HEAD) and 8 <= timer <= 12:
		return WINDOW_HEAD if action in (LEFT_HEAD, RIGHT_HEAD) else WINDOW_BODY
	if action == STAR_PUNCH and 11 <= timer <= 16:
		return WINDOW_STAR
	return WINDOW_NONE


class MacVM:
	def __init__(self):
		self.action = NEUTRAL
		self.timer = 0
		self.connected = 0
		self.hearts = 20
		self.stars = 1
		self.result = RESULT_NONE
		self.window = WINDOW_NONE
		self.can = 1

	def update_can(self, fight_active=True):
		self.can = 1 if fight_active and self.action == NEUTRAL and self.hearts != 0 else 0

	def start(self, action, timer):
		self.action = action
		self.timer = timer
		self.connected = 0
		self.result = RESULT_STARTED
		self.update_can()

	def frame(self, now, pressed, fight_active=True):
		self.update_can(fight_active)
		if not fight_active:
			self.result = RESULT_LOCKED
			return
		if self.timer:
			self.timer -= 1
			self.window = active_window(self.action, self.timer)
			if self.timer == 0:
				self.action = NEUTRAL
				self.connected = 0
				self.window = WINDOW_NONE
				self.result = RESULT_ENDED
				self.update_can()
			else:
				self.result = RESULT_TICK
			return
		self.window = WINDOW_NONE
		if pressed & PO_INPUT_LEFT:
			self.start(DODGE_LEFT, 14)
			return
		if pressed & PO_INPUT_RIGHT:
			self.start(DODGE_RIGHT, 14)
			return
		if pressed & PO_INPUT_DOWN:
			self.start(DUCK, 18)
			return
		if not self.can:
			self.result = RESULT_LOCKED if pressed else RESULT_NONE
			return
		if now & PO_INPUT_UP:
			if pressed & PO_INPUT_B:
				self.hearts -= 1
				self.start(LEFT_HEAD, 18)
				return
			if pressed & PO_INPUT_A:
				self.hearts -= 1
				self.start(RIGHT_HEAD, 18)
				return
		else:
			if pressed & PO_INPUT_B:
				self.hearts -= 1
				self.start(LEFT_BODY, 16)
				return
			if pressed & PO_INPUT_A:
				self.hearts -= 1
				self.start(RIGHT_BODY, 16)
				return
		if pressed & PO_INPUT_START:
			if self.stars == 0:
				self.result = RESULT_NO_STARS
			else:
				self.stars -= 1
				self.start(STAR_PUNCH, 26)
			return
		self.result = RESULT_NONE


def main():
	vm = MacVM()
	prev = 0
	sequence = {}
	sequence[1] = PO_INPUT_B
	sequence[30] = PO_INPUT_UP | PO_INPUT_A
	sequence[60] = PO_INPUT_START
	sequence[95] = PO_INPUT_LEFT
	print('frame,input,pressed,action,timer,result,can,window,hearts,stars')
	for frame in range(0, 125):
		now = sequence.get(frame, 0)
		pressed = now & (now ^ prev)
		vm.frame(now, pressed)
		print(f'{frame},{now:02X},{pressed:02X},{vm.action},{vm.timer},{vm.result},{vm.can},{vm.window},{vm.hearts},{vm.stars}')
		prev = now


if __name__ == '__main__':
	main()
