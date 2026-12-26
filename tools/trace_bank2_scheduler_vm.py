#!/usr/bin/env python3
"""Trace the bank-2 scheduler rows produced by the v26 generator."""

from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from pathlib import Path


def main() -> None:
	parser = argparse.ArgumentParser()
	parser.add_argument("rom", type=Path)
	parser.add_argument("--csv", action="store_true")
	args = parser.parse_args()

	# Keep this simple and deterministic: reuse the generator docs output and parse
	# the row lines into either readable text or CSV.
	tool = Path(__file__).with_name("generate_bank2_scheduler_data.py")
	text = subprocess.check_output([sys.executable, str(tool), str(args.rom), "--docs"], text=True)

	rows: list[tuple[str, str, str, str, str]] = []
	current = ""
	for line in text.splitlines():
		if line.startswith("## ") and not line.startswith("## Candidate"):
			current = line[3:]
		if line.startswith("base $"):
			base = line[6:8]
			parts = line.split("ptrs=$", 1)
			row_hex = parts[0].split(":", 1)[1].strip()
			ptrs = parts[1].split()[0]
			next_code = line.rsplit("next=", 1)[1]
			rows.append((current, base, ptrs, next_code, row_hex))

	if args.csv:
		writer = csv.writer(sys.stdout)
		writer.writerow(["opponent", "row_base", "ptrs", "next", "row_bytes"])
		writer.writerows(rows)
	else:
		for opponent, base, ptrs, next_code, row_hex in rows:
			print(f"{opponent:12s} base=${base} ptrs=${ptrs} next=${next_code} row={row_hex}")


if __name__ == "__main__":
	main()
