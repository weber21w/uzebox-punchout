#!/usr/bin/env python3
"""Regenerate and print bank-3 scheduler rows."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument("rom", type=Path)
	args = ap.parse_args()
	root = Path(__file__).resolve().parents[1]
	tool = Path(__file__).with_name("generate_bank3_scheduler_data.py")
	subprocess.check_call([sys.executable, str(tool), str(args.rom),
		"--src", str(root / "src/PunchOutBank3Scheduler.c"),
		"--hdr", str(root / "src/PunchOutBank3Scheduler.h"),
		"--streams-src", str(root / "src/PunchOutBank3Streams.c"),
		"--streams-hdr", str(root / "src/PunchOutBank3Streams.h"),
		"--doc", str(root / "docs/bank3_scheduler_streams.md")])
	print((root / "docs/bank3_scheduler_streams.md").read_text())


if __name__ == "__main__":
	main()
