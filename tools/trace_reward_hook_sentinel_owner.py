#!/usr/bin/env python3
"""Trace v53 reward override sentinel ownership.

v52 made ApplyMacPunchHit() seed the damage/score no-override sentinels before
calling the bank hook chain, but Bank1ContactVM_OnMacHit() still reset those
sentinels internally. v53 removes that bank-local reset so the core is the only
owner of the defaults and Bank 1 cannot wipe an override if hooks are reordered
or replaced by direct ROM routines later.
"""

import csv
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CORE = ROOT / "src" / "PunchOutCore.c"
BANK1 = ROOT / "src" / "PunchOutBank1ContactVM.c"


def function_body(text: str, name: str) -> str:
	start = text.index(name)
	brace = text.index("{", start)
	depth = 0
	for i in range(brace, len(text)):
		ch = text[i]
		if ch == "{":
			depth += 1
		elif ch == "}":
			depth -= 1
			if depth == 0:
				return text[brace + 1:i]
	raise RuntimeError(f"function body not found: {name}")


def core_seeds_before_first_hook() -> tuple[bool, bool]:
	text = CORE.read_text()
	func_start = text.index("static void ApplyMacPunchHit")
	first_hook = text.index("PO_Bank1ContactVM_OnMacHit", func_start)
	prefix = text[func_start:first_hook]
	return "damage_override = 0xFF;" in prefix, "score_override = 0xFFFF;" in prefix


def bank1_resets_sentinels() -> tuple[bool, bool]:
	body = function_body(BANK1.read_text(), "PO_Bank1ContactVM_OnMacHit")
	return "*damage_override = 0xFF;" in body, "*score_override = 0xFFFF;" in body


def main() -> int:
	core_damage, core_score = core_seeds_before_first_hook()
	bank1_damage, bank1_score = bank1_resets_sentinels()
	ok = core_damage and core_score and not bank1_damage and not bank1_score
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"core_seeds_damage",
		"core_seeds_score",
		"bank1_resets_damage",
		"bank1_resets_score",
		"reorder_safe",
		"result",
	])
	writer.writerow([
		"v52_mixed_ownership",
		"1",
		"1",
		"1",
		"1",
		"0",
		"bank1_can_wipe_prior_override",
	])
	writer.writerow([
		"v53_core_only_ownership",
		"1" if core_damage else "0",
		"1" if core_score else "0",
		"1" if bank1_damage else "0",
		"1" if bank1_score else "0",
		"1" if ok else "0",
		"stable_chain" if ok else "ownership_still_mixed",
	])
	return 0 if ok else 1


if __name__ == "__main__":
	raise SystemExit(main())
