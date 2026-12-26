#!/usr/bin/env python3
"""Trace the ROM-derived bank-1 scheduler/stream path used by v30."""
from __future__ import annotations

from pathlib import Path
import argparse
import csv
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_bank1_scheduler_data import BankReader, build_profile_rows, read_prg, BANK_ID, MATCHES, ROW_BASES


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument("rom", type=Path)
	ap.add_argument("--csv", action="store_true")
	args = ap.parse_args()

	prg = read_prg(args.rom)
	reader = BankReader(prg[BANK_ID * 0x2000:(BANK_ID + 1) * 0x2000])
	rows = []
	for name, matchup, profile, label in MATCHES:
		sched, script, table = build_profile_rows(reader, profile)
		for base, row in zip(ROW_BASES, sched):
			ptr0 = row[0] | (row[1] << 8)
			ptr1 = row[2] | (row[3] << 8)
			rows.append({
				"opponent": label,
				"body_bank": f"{BANK_ID:02X}",
				"matchup": f"{matchup:02X}",
				"profile": f"{profile:04X}",
				"script": f"{script:04X}",
				"table": f"{table:04X}",
				"row_base": f"{base:02X}",
				"ptr0": f"{ptr0:04X}",
				"ptr1": f"{ptr1:04X}",
				"row": " ".join(f"{b:02X}" for b in row),
			})

	if args.csv:
		w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0].keys()))
		w.writeheader()
		w.writerows(rows)
		return

	for row in rows:
		print(f"{row['opponent']} bank=${row['body_bank']} match=${row['matchup']} profile=${row['profile']} script=${row['script']} table=${row['table']}")
		print(f"  ${row['row_base']}: {row['row']}  ptrs=${row['ptr0']}/${row['ptr1']}")


if __name__ == "__main__":
	main()
