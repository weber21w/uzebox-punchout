#!/usr/bin/env python3
"""Trace v56 unconditional selector-bridge ownership release.

v55 released contact ownership only when PO_ActionSetVM_TrySelect() returned a
selected/bad-pointer result. If another path locked or replaced $36 before the
selector VM consumed the bridge, TrySelect() could return LOCKED/IDLE/BLOCKED
and skip the release call. v56 runs the release check after every TrySelect()
result so bridge ownership follows the actual $36 state.
"""

import csv
import sys


RESULT_SELECTED = "selected"
RESULT_BAD_PTR = "bad_ptr"
RESULT_LOCKED = "locked"
RESULT_IDLE = "idle"
RESULT_BLOCKED = "blocked"


def release_if_consumed(v56: bool, result: str, ram36: int, owned: int, flags36: int) -> tuple[int, int, str]:
	should_call = v56 or result in (RESULT_SELECTED, RESULT_BAD_PTR)
	if not should_call:
		return owned, flags36, "release_not_called"
	if owned == 0:
		return owned, flags36, "release_no_owner"
	if (ram36 & 0x80) == 0 and ram36 == flags36:
		return owned, flags36, "release_still_pending"
	return 0, 0, "release_dropped_owner"


def simulate_case(case: str, result: str, before36: int, v56: bool) -> list[str | int]:
	before_owned = 1
	before_flags36 = 0x02
	after_owned, after_flags36, event = release_if_consumed(v56, result, before36, before_owned, before_flags36)
	return [
		case,
		"v56" if v56 else "v55",
		result,
		f"{before36:02X}",
		before_owned,
		f"{before_flags36:02X}",
		f"{before36:02X}",
		after_owned,
		f"{after_flags36:02X}",
		event,
	]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"case",
		"model",
		"tryselect_result",
		"before_36",
		"before_owned",
		"before_owned_flags36",
		"after_36",
		"after_owned",
		"after_owned_flags36",
		"event",
	])
	cases = [
		("pending_bridge_waits", RESULT_IDLE, 0x02),
		("selector_consumed_selected", RESULT_SELECTED, 0x80),
		("selector_locked_before_try", RESULT_LOCKED, 0x80),
		("selector_replaced_before_try", RESULT_IDLE, 0x04),
		("selector_blocked_after_replace", RESULT_BLOCKED, 0x00),
	]
	for case, result, before36 in cases:
		writer.writerow(simulate_case(case, result, before36, False))
		writer.writerow(simulate_case(case, result, before36, True))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
