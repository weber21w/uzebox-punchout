#!/usr/bin/env python3
"""Trace v72 round-lock cleanup result priority.

v71 split true $B457 pending cleanup from completed $B457 residue, but the
aggregate result still prioritized residue ahead of active FX/freeze/selector
cleanup. v72 keeps the same cleanup mask and RAM behavior but treats residue as
lowest-priority reporting when other active contact state was cleared too.
"""

import csv
import sys

IDLE = 0x00
PENDING_CLEAR = 0x0A
RESIDUE_CLEAR = 0x0F
FX_CLEAR = 0x08
FX_STALE_CLEAR = 0x0D
FREEZE_CLEAR = 0x07
SELECTOR_CLEAR = 0x09

MASK_PENDING = 0x01
MASK_FX = 0x02
MASK_FREEZE = 0x04
MASK_SELECTOR = 0x08
MASK_RESIDUE = 0x10


def b457_state_is_armed(ram: dict[str, int]) -> bool:
	return any(ram.get(k, 0) != 0 for k in ("pending", "CF", "D5", "D7", "C1", "03C1", "03C3", "03C4", "05D2"))


def b457_pending_payload_is_armed(ram: dict[str, int]) -> bool:
	if ram.get("pending", 0) != 0:
		return True
	if ram.get("queued_contact_byte", 0) != 0:
		return True
	if ram.get("queued_hit_kind", 0xFF) != 0xFF:
		return True
	if ram.get("queued_control_reason", 0) != 0:
		return True
	if ram.get("03C3", 0) != 0:
		return True
	if (ram.get("D5", 0) & 0x80) != 0:
		return True
	if (ram.get("D7", 0) & 0x80) != 0:
		return True
	return False


def clear_pending_or_residue(ram: dict[str, int]) -> int:
	if not b457_state_is_armed(ram):
		return IDLE
	active = b457_pending_payload_is_armed(ram)
	for k in ("pending", "queued_contact_byte", "CF", "D5", "D7", "C1", "03C1", "03C3", "03C4", "05D2"):
		ram[k] = 0
	ram["queued_hit_kind"] = 0xFF
	ram["queued_control_reason"] = 0
	return PENDING_CLEAR if active else RESIDUE_CLEAR


def known_fx70(v: int) -> bool:
	return v in (0x48, 0x49)


def fx_latch_valid(ram: dict[str, int]) -> bool:
	return (ram.get("60", 0) & 0x80) != 0 and ram.get("61", 0) != 0 and ram.get("70", 0) == ram.get("61", 0)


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


def cleanup(ram: dict[str, int], residue_lowest: bool) -> tuple[int, int]:
	mask = 0
	b457_result = clear_pending_or_residue(ram)
	if b457_result == PENDING_CLEAR:
		mask |= MASK_PENDING
	elif b457_result == RESIDUE_CLEAR:
		mask |= MASK_RESIDUE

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
		return b457_result, mask
	if not residue_lowest and mask & MASK_RESIDUE:
		return b457_result, mask
	if mask & MASK_FX:
		return fx_result, mask
	if mask & MASK_FREEZE:
		return freeze_result, mask
	if mask & MASK_SELECTOR:
		return selector_result, mask
	if mask & MASK_RESIDUE:
		return b457_result, mask
	return IDLE, mask


def cases() -> list[tuple[str, dict[str, int]]]:
	return [
		("residue_only", {"CF": 1, "C1": 0x99, "03C1": 0x0A}),
		("residue_valid_fx", {"CF": 1, "C1": 0x99, "03C1": 0x0A, "60": 0x81, "61": 0x48, "70": 0x48}),
		("residue_freeze_selector", {"CF": 1, "03C1": 0x0A, "0322": 6, "36": 0x02}),
		("true_pending_valid_fx", {"pending": 1, "queued_contact_byte": 0x20, "queued_hit_kind": 0, "queued_control_reason": 1, "CF": 1, "D5": 0x80, "D7": 0x80, "03C3": 1, "60": 0x81, "61": 0x48, "70": 0x48}),
		("valid_fx_only", {"60": 0x81, "61": 0x49, "70": 0x49}),
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"v71_final_result",
		"v71_clear_mask",
		"v72_final_result",
		"v72_clear_mask",
	])
	for name, base in cases():
		r71, m71 = cleanup(dict(base), residue_lowest=False)
		r72, m72 = cleanup(dict(base), residue_lowest=True)
		writer.writerow([name, f"{r71:02X}", f"{m71:02X}", f"{r72:02X}", f"{m72:02X}"])
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
