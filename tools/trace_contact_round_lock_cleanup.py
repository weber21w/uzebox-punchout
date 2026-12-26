#!/usr/bin/env python3
"""Trace v70 aggregate round-lock contact cleanup reporting.

The v69 core called ClearPending, ClearFx, ClearFrameFreeze, and
ClearSelectorRequest separately. If several states were cleared in one
round-lock frame, the final debug result came from the last cleanup in that
sequence. v70 centralizes the sequence, keeps a bitmask of every cleanup class,
and reports the highest-priority input-side clear as the final result.
"""

import csv
import sys

PENDING_CLEAR = 10
FX_CLEAR = 8
FX_STALE_CLEAR = 13
FREEZE_CLEAR = 7
SELECTOR_CLEAR = 9
IDLE = 0

MASK_PENDING = 0x01
MASK_FX = 0x02
MASK_FREEZE = 0x04
MASK_SELECTOR = 0x08


def clear_pending(ram: dict[str, int]) -> int:
	if ram.get("pending", 0) == 0:
		return IDLE
	ram["pending"] = 0
	return PENDING_CLEAR


def fx_latch_valid(ram: dict[str, int]) -> bool:
	return (ram.get("60", 0) & 0x80) != 0 and ram.get("61", 0) != 0 and ram.get("70", 0) == ram.get("61", 0)


def known_fx70(v: int) -> bool:
	return v in (0x48, 0x49)


def clear_fx(ram: dict[str, int]) -> int:
	latch = ram.get("60", 0)
	code = ram.get("61", 0)
	code70 = ram.get("70", 0)
	if latch == 0 and code == 0 and not known_fx70(code70):
		return IDLE
	result = FX_CLEAR if fx_latch_valid(ram) else FX_STALE_CLEAR
	ram["60"] = 0
	ram["61"] = 0
	if latch != 0 or code != 0 or known_fx70(code70):
		ram["70"] = 0
	return result


def clear_freeze(ram: dict[str, int]) -> int:
	if ram.get("0322", 0) == 0:
		return IDLE
	ram["0322"] = 0
	ram["0321"] = 0
	return FREEZE_CLEAR


def clear_selector(ram: dict[str, int]) -> int:
	flags36 = ram.get("36", 0)
	if (flags36 & 0x80) == 0 and (flags36 & 0x0F) != 0:
		ram["36"] = 0
		return SELECTOR_CLEAR
	return IDLE


def clear_v69(ram: dict[str, int]) -> tuple[int, int]:
	result = IDLE
	for fn in (clear_pending, clear_fx, clear_freeze, clear_selector):
		r = fn(ram)
		if r != IDLE:
			result = r
	return result, 0


def clear_v70(ram: dict[str, int]) -> tuple[int, int]:
	mask = 0
	pending_result = clear_pending(ram)
	if pending_result != IDLE:
		mask |= MASK_PENDING
	fx_result = clear_fx(ram)
	if fx_result != IDLE:
		mask |= MASK_FX
	freeze_result = clear_freeze(ram)
	if freeze_result != IDLE:
		mask |= MASK_FREEZE
	selector_result = clear_selector(ram)
	if selector_result != IDLE:
		mask |= MASK_SELECTOR
	if mask & MASK_PENDING:
		return pending_result, mask
	if mask & MASK_FX:
		return fx_result, mask
	if mask & MASK_FREEZE:
		return freeze_result, mask
	if mask & MASK_SELECTOR:
		return selector_result, mask
	return IDLE, mask


def cases() -> list[tuple[str, dict[str, int]]]:
	return [
		("pending_fx_freeze_selector", {"pending": 1, "60": 0x81, "61": 0x48, "70": 0x48, "0322": 6, "36": 0x02}),
		("pending_freeze", {"pending": 1, "0322": 3}),
		("valid_fx_freeze_selector", {"60": 0x81, "61": 0x49, "70": 0x49, "0322": 4, "36": 0x08}),
		("stale_fx_selector", {"60": 0x81, "61": 0x48, "70": 0x49, "36": 0x02}),
		("selector_only", {"36": 0x02}),
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"v69_final_result",
		"v69_clear_mask",
		"v70_final_result",
		"v70_clear_mask",
	])
	for name, base in cases():
		v69 = dict(base)
		v70 = dict(base)
		r69, m69 = clear_v69(v69)
		r70, m70 = clear_v70(v70)
		writer.writerow([name, f"{r69:02X}", f"{m69:02X}", f"{r70:02X}", f"{m70:02X}"])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
