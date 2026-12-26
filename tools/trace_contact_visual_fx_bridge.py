#!/usr/bin/env python3
"""Trace v44 contact-owned visual/audio FX application.

v41/v42 moved hit sounds to the contact $60/$61/$70 latch. v44 uses the same
consumed FX event to drive the core-visible hit flash / camera shake timers,
leaving direct writes only as the non-contact-VM fallback path.
"""

import csv
import sys

FX_NONE = 0
FX_MAC_HIT = 1
FX_OPPONENT_HIT = 2
FX_OTHER = 3


def fx_for_code(code: int) -> int:
	if code == 0x48:
		return FX_MAC_HIT
	if code == 0x49:
		return FX_OPPONENT_HIT
	if code != 0:
		return FX_OTHER
	return FX_NONE


def apply_contact_fx(fx: int, sound_id: int, screen_flash: int, camera_shake: int) -> tuple[int, int, int]:
	if fx == FX_MAC_HIT:
		sound_id = 1
		if screen_flash < 3:
			screen_flash = 3
	elif fx == FX_OPPONENT_HIT:
		sound_id = 2
		if camera_shake < 5:
			camera_shake = 5
	return sound_id, screen_flash, camera_shake


def consume_latch(code: int, initial_flash: int = 0, initial_shake: int = 0) -> list[str | int]:
	before_60 = 0x81 if code != 0 else 0x00
	before_61 = code
	before_70 = code
	fx = fx_for_code(before_61) if (before_60 & 0x80) != 0 else FX_NONE
	sound, flash, shake = apply_contact_fx(fx, 0, initial_flash, initial_shake)
	after_60 = 0x00 if fx != FX_NONE else before_60
	after_61 = 0x00 if fx != FX_NONE else before_61
	return [
		f"{code:02X}",
		f"{before_60:02X}",
		f"{before_61:02X}",
		f"{before_70:02X}",
		f"{fx:02X}",
		sound,
		initial_flash,
		flash,
		initial_shake,
		shake,
		f"{after_60:02X}",
		f"{after_61:02X}",
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"fx_code",
		"before_60",
		"before_61",
		"before_70",
		"fx_event",
		"sound_id",
		"flash_before",
		"flash_after",
		"shake_before",
		"shake_after",
		"after_60",
		"after_61",
	])
	cases = [
		("mac_hit", 0x48, 0, 0),
		("mac_hit_existing_flash", 0x48, 5, 0),
		("opponent_hit", 0x49, 0, 0),
		("opponent_hit_existing_shake", 0x49, 0, 8),
		("unknown_fx", 0x55, 0, 0),
		("empty_latch", 0x00, 0, 0),
	]
	for name, code, initial_flash, initial_shake in cases:
		writer.writerow([name] + consume_latch(code, initial_flash, initial_shake))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
