#!/usr/bin/env python3
"""Print conservative bank-3 $C550 frame-command bindings."""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from pathlib import Path


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument("rom", type=Path)
	ap.add_argument("--csv", action="store_true")
	args = ap.parse_args()
	root = Path(__file__).resolve().parents[1]
	tool = Path(__file__).with_name("generate_bank3_framecmd_data.py")
	subprocess.check_call([sys.executable, str(tool), str(args.rom),
		"--src", str(root / "src/PunchOutBank3FrameCommands.c"),
		"--hdr", str(root / "src/PunchOutBank3FrameCommands.h"),
		"--doc", str(root / "docs/bank3_frame_command_bindings.md"),
		"--audit", str(root / "docs/bank3_frame_command_table_audit.csv"),
		"--emissions", str(root / "docs/bank3_b196_frame_code_emissions.csv")])
	rows: list[list[str]] = []
	with (root / "docs/bank3_frame_command_table_audit.csv").open(newline="") as f:
		reader = csv.DictReader(f)
		for row in reader:
			if row["status"] == "proven":
				rows.append([row["opponent"], row["frame_code"], row["table_index"], row["ptr"], row["status"]])
	if args.csv:
		w = csv.writer(sys.stdout)
		w.writerow(["opponent", "frame_code", "table_index", "ptr", "status"])
		w.writerows(rows)
		return
	for opponent, frame_code, table_index, ptr, status in rows:
		print(f"{opponent:16s} code=${frame_code} index=${table_index} ptr=${ptr} {status}")


if __name__ == "__main__":
	main()
