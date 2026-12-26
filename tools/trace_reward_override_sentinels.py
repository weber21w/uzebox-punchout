#!/usr/bin/env python3
"""Trace v52 Mac-hit reward override sentinel ownership.

v38 added bank-specific Mac-hit reward hooks, but PunchOutCore.c still relied on
Bank1ContactVM_OnMacHit() to seed the shared damage/score override sentinels.
v52 makes ApplyMacPunchHit() initialize those sentinels before the bank hook
chain starts, so the core owns the default no-override state.
"""

import csv
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CORE = ROOT / "src" / "PunchOutCore.c"


def source_has_core_defaults() -> tuple[bool, bool, bool]:
	text = CORE.read_text()
	func_start = text.index("static void ApplyMacPunchHit")
	first_hook = text.index("PO_Bank1ContactVM_OnMacHit", func_start)
	prefix = text[func_start:first_hook]
	damage = "damage_override = 0xFF;" in prefix
	score = "score_override = 0xFFFF;" in prefix
	return damage, score, damage and score


def main() -> int:
	damage, score, ok = source_has_core_defaults()
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"core_damage_default_before_first_hook",
		"core_score_default_before_first_hook",
		"damage_override",
		"score_override",
		"result",
	])
	writer.writerow([
		"v51_core_unowned_default",
		"0",
		"0",
		"bank1_hook_seeded_or_prior_state",
		"bank1_hook_seeded_or_prior_state",
		"fragile_chain",
	])
	writer.writerow([
		"v52_core_owned_default",
		"1" if damage else "0",
		"1" if score else "0",
		"FF",
		"FFFF",
		"stable_chain" if ok else "missing_default",
	])
	return 0 if ok else 1


if __name__ == "__main__":
	raise SystemExit(main())
