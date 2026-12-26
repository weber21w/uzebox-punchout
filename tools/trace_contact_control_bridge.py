#!/usr/bin/env python3
"""Emit the v39 contact/control bridge rows.

This trace intentionally separates two paths:

- Mac hits still run through the translated $B457 downstream contact-byte VM.
- Opponent whiff/hit now enter PunchOutContactVM as named contact-side
  selector writes instead of being queued directly through PunchOutControlVM.
"""

import csv
import sys

MAC_ROWS = [
	("mac_body_hit", "b457_contact_byte", "20", "02", "07", "6", "1", "0"),
	("mac_head_hit", "b457_contact_byte", "10", "02", "07", "3", "0", "0"),
	("mac_counter_hit", "b457_contact_byte", "60", "02", "07", "6", "1", "1"),
	("mac_star_hit", "b457_contact_byte", "30", "02", "07", "9", "1", "0"),
]

OPPONENT_ROWS = [
	("opponent_whiff", "selector_bridge", "00", "08", "02", "0", "0", "0"),
	("opponent_hit", "selector_bridge", "00", "02", "07", "0", "0", "0"),
]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow([
		"reason",
		"path",
		"contact_byte",
		"flags36",
		"selected_hint",
		"freeze_0322",
		"flag_03c5",
		"flag_03cb",
	])
	writer.writerows(MAC_ROWS)
	writer.writerows(OPPONENT_ROWS)
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
