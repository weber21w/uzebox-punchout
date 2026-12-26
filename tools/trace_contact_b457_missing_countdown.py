#!/usr/bin/env python3
"""Trace v87 recovery when live translated $B457 work loses the $03C3 countdown."""

import csv
import sys

IDLE = 0x00
NORMAL_PATH = 0x01
MISSING_COUNTDOWN_CLEAR = 0x1A


def pending_payload_is_armed(s: dict[str, int]) -> bool:
    return bool(
        s["pending"]
        or s["queued_contact"]
        or s["queued_hit_kind"] != 0xFF
        or s["queued_control_reason"]
        or s["c3"]
        or (s["d5"] & 0x80)
        or (s["d7"] & 0x80)
    )


def clear_inflight(s: dict[str, int]) -> None:
    s["pending"] = 0
    s["queued_contact"] = 0
    s["queued_hit_kind"] = 0xFF
    s["queued_control_reason"] = 0
    s["cf"] = 0
    s["d5"] = 0
    s["d7"] = 0
    s["c1"] = 0
    s["c31"] = 0
    s["c3"] = 0
    s["c4"] = 0
    s["d2"] = 0


def frame_v86(s: dict[str, int]) -> int:
    if s["cf"] == 0:
        return IDLE
    if s["c3"] == 0:
        return IDLE
    return NORMAL_PATH


def frame_v87(s: dict[str, int]) -> int:
    if s["cf"] == 0:
        return IDLE
    if s["c3"] != 0:
        return NORMAL_PATH
    if not pending_payload_is_armed(s):
        return IDLE
    s["drop_contact"] = s["queued_contact"]
    s["drop_hit_kind"] = s["queued_hit_kind"]
    s["drop_control_reason"] = s["queued_control_reason"]
    clear_inflight(s)
    return MISSING_COUNTDOWN_CLEAR


def hx(value: int) -> str:
    return f"{value:02X}"


def main() -> int:
    cases = [
        ("valid_sidecar_missing_countdown", 1, 0x20, 0x00, 0x02, 0, 0x00, 0x00, 1, 1, 0x99, 0x00),
        ("ram_high_gate_missing_countdown", 0, 0x00, 0xFF, 0x00, 0, 0x80, 0x00, 1, 1, 0x99, 0x00),
        ("valid_active_countdown", 1, 0x10, 0x01, 0x03, 1, 0x80, 0x80, 1, 1, 0x99, 0x00),
        ("completed_residue_only", 0, 0x00, 0xFF, 0x00, 0, 0x00, 0x00, 0, 0, 0x99, 0x0A),
        ("cf_only_residue", 0, 0x00, 0xFF, 0x00, 0, 0x00, 0x00, 0, 0, 0x00, 0x00),
    ]
    writer = csv.writer(sys.stdout)
    writer.writerow([
        "case", "pending", "queued_contact", "queued_hit_kind",
        "queued_control_reason", "03C3", "D5", "D7", "03C4", "05D2",
        "C1", "03C1", "v86_result", "v86_state_still_armed",
        "v87_result", "v87_state_still_armed", "v87_drop_contact",
        "v87_drop_hit_kind", "v87_drop_control_reason", "v87_CF", "v87_C1",
        "v87_03C1",
    ])
    for name, pending, contact, kind, control, c3, d5, d7, c4, d2, c1, c31 in cases:
        initial = {
            "cf": 1, "pending": pending, "queued_contact": contact,
            "queued_hit_kind": kind, "queued_control_reason": control,
            "c3": c3, "d5": d5, "d7": d7, "c4": c4, "d2": d2,
            "c1": c1, "c31": c31,
        }
        old = dict(initial)
        new = dict(initial)
        old_result = frame_v86(old)
        new_result = frame_v87(new)
        writer.writerow([
            name, hx(pending), hx(contact), hx(kind), hx(control), hx(c3),
            hx(d5), hx(d7), hx(c4), hx(d2), hx(c1), hx(c31),
            hx(old_result), int(pending_payload_is_armed(old)),
            hx(new_result), int(pending_payload_is_armed(new)),
            hx(new.get("drop_contact", 0)), hx(new.get("drop_hit_kind", 0xFF)),
            hx(new.get("drop_control_reason", 0)), hx(new["cf"]), hx(new["c1"]),
            hx(new["c31"]),
        ])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
