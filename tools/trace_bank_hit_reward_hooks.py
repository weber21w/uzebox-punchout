#!/usr/bin/env python3
"""Emit the current provisional bank-specific Mac-hit reward hook table.

This does not need the Punch-Out ROM. It documents the C bridge values used by
PunchOutBank2/3/4/5ContactVM_OnMacHit() so later ROM-accurate replacement can
compare against a stable scaffold table.
"""

import csv
import sys

ROWS = [
	('2', 'Von Kaiser', 'counter window', 'counter', '2', '200'),
	('2', 'Great Tiger', 'counter window', 'counter', '3', '300'),
	('2', 'Von Kaiser', 'special star', 'star', '8', '500'),
	('2', 'Great Tiger', 'special star', 'star', '9', '600'),
	('3', 'Bald Bull', 'normal counter window', 'counter', '4', '400'),
	('3', 'Bald Bull', 'charge counter window', 'counter', '6', '700'),
	('3', 'Bald Bull', 'charge star', 'star', '10', '800'),
	('3', 'Mr. Sandman', 'counter window', 'counter', '3', '300'),
	('3', 'Mr. Sandman', 'heavy star', 'star', '8', '500'),
	('4', 'Soda Popinski', 'counter/special window', 'counter', '4', '400'),
	('4', 'Soda Popinski', 'special star', 'star', '9', '600'),
	('4', 'Super Macho Man', 'spin/special counter', 'counter', '5', '600'),
	('4', 'Super Macho Man', 'spin/special star', 'star', '10', '700'),
	('5', 'Piston Honda', 'rush/special counter', 'counter', '5', '500'),
	('5', 'Piston Honda', 'rush/special star', 'star', '10', '700'),
	('5', 'Mike Tyson', 'blitz/special counter', 'counter', '6', '800'),
	('5', 'Mike Tyson', 'blitz/special star', 'star', '12', '900'),
]


def main() -> int:
	writer = csv.writer(sys.stdout)
	writer.writerow(['bank', 'opponent', 'case', 'hit_kind', 'damage_override', 'score_override'])
	writer.writerows(ROWS)
	return 0


if __name__ == '__main__':
	raise SystemExit(main())
