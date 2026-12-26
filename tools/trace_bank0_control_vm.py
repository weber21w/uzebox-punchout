#!/usr/bin/env python3
"""Preview V10's provisional bank-0 control reason -> selector mapping."""
from __future__ import annotations

REASONS = [
	("INIT_REQUEST", 0x00, 0x80, 0x00),
	("MAC_BODY_HIT", 0x02, 0x00, 0x07),
	("MAC_HEAD_HIT", 0x01, 0x00, 0x01),
	("MAC_COUNTER_HIT", 0x04, 0x00, 0x06),
	("MAC_STAR_HIT", 0x04, 0x00, 0x06),
	("OPPONENT_WHIFF", 0x08, 0x00, 0x02),
	("OPPONENT_HIT", 0x02, 0x00, 0x07),
]

print("reason,$36,$37,selected_hint")
for name, flags36, req37, selected in REASONS:
	print(f"{name},${flags36:02X},${req37:02X},${selected:02X}")
