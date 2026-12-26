#!/usr/bin/env python3
"""Trace v88 recovery when a queued $B457 hit loses both active-side gates."""

import csv
import sys

IDLE = 0x00
WAIT = 0x01
NORMAL_ACTIVE_PATH = 0x02
SOUND_ONLY = 0x03
SELECTOR_BUSY_WAIT = 0x15
MISSING_ACTIVE_GATE_CLEAR = 0x1B


def queued_sidecar_is_dirty(s: dict[str, int]) -> bool:
    return bool(
        s["pending"]
        or s["queued_contact"]
        or s["queued_hit_kind"] != 0xFF
        or s["queued_control_reason"]
    )


def active_gate_is_present(s: dict[str, int]) -> bool:
    return bool((s["d5"] & 0x80) or (s["d7"] & 0x80))


def selector_low_request_is_pending(s: dict[str, int]) -> bool:
    return not (s["flags36"] & 0x80) and bool(s["flags36"] & 0x0F)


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


def frame_v87(s: dict[str, int]) -> int:
    c3 = s["c3"]
    if s["cf"] == 0 or c3 == 0:
        return IDLE
    if c3 == 1 and selector_low_request_is_pending(s):
        return SELECTOR_BUSY_WAIT
    if c3 & 0x80:
        s["c3"] = c3 & 0x7F
        return SOUND_ONLY
    if active_gate_is_present(s):
        return NORMAL_ACTIVE_PATH

    # Existing provisional $B4FB side path: this never reaches completion by
    # itself. Below five it eventually raises the countdown; at five it waits.
    if c3 < 5:
        if s["c4"]:
            s["c4"] -= 1
        if s["c4"] == 0:
            s["c4"] = s["d2"]
            s["c3"] = c3 + 1
    return WAIT


def frame_v88(s: dict[str, int]) -> int:
    c3 = s["c3"]
    if s["cf"] == 0 or c3 == 0:
        return IDLE
    if not (c3 & 0x80) and queued_sidecar_is_dirty(s) and not active_gate_is_present(s):
        s["drop_contact"] = s["queued_contact"]
        s["drop_hit_kind"] = s["queued_hit_kind"]
        s["drop_control_reason"] = s["queued_control_reason"]
        clear_inflight(s)
        return MISSING_ACTIVE_GATE_CLEAR
    return frame_v87(s)


def hx(value: int) -> str:
    return f"{value:02X}"


def main() -> int:
    cases = [
        # name, pending, contact, kind, control, c3, d5, d7, c4, d2, flags36
        ("queued_gate_loss_at_completion", 1, 0x20, 0x00, 0x02, 1, 0x00, 0x00, 1, 1, 0x00),
        ("queued_gate_loss_hidden_by_selector", 1, 0x10, 0x01, 0x03, 1, 0x00, 0x00, 1, 1, 0x08),
        ("queued_gate_loss_mid_countdown", 1, 0x60, 0x02, 0x04, 3, 0x00, 0x00, 1, 1, 0x00),
        ("ram_only_b4fb_side_path", 0, 0x00, 0xFF, 0x00, 2, 0x00, 0x00, 1, 1, 0x00),
        ("valid_d5_active_gate", 1, 0x30, 0x03, 0x05, 1, 0x80, 0x00, 1, 1, 0x00),
        ("valid_d7_active_gate", 1, 0x20, 0x00, 0x02, 1, 0x00, 0x80, 1, 1, 0x00),
        ("sound_only_high_countdown", 1, 0x20, 0x00, 0x02, 0x81, 0x00, 0x00, 1, 1, 0x00),
    ]

    writer = csv.writer(sys.stdout)
    writer.writerow([
        "case", "pending", "queued_contact", "queued_hit_kind",
        "queued_control_reason", "03C3", "D5", "D7", "03C4", "05D2",
        "36", "v87_result", "v87_03C3_after", "v87_state_still_armed",
        "v88_result", "v88_03C3_after", "v88_state_still_armed",
        "v88_drop_contact", "v88_drop_hit_kind", "v88_drop_control_reason",
        "v88_CF",
    ])

    for name, pending, contact, kind, control, c3, d5, d7, c4, d2, flags36 in cases:
        initial = {
            "cf": 1,
            "pending": pending,
            "queued_contact": contact,
            "queued_hit_kind": kind,
            "queued_control_reason": control,
            "c3": c3,
            "d5": d5,
            "d7": d7,
            "c4": c4,
            "d2": d2,
            "c1": 0x99,
            "c31": 0,
            "flags36": flags36,
        }
        old = dict(initial)
        new = dict(initial)
        old_result = frame_v87(old)
        new_result = frame_v88(new)
        writer.writerow([
            name, hx(pending), hx(contact), hx(kind), hx(control), hx(c3),
            hx(d5), hx(d7), hx(c4), hx(d2), hx(flags36),
            hx(old_result), hx(old["c3"]), int(bool(queued_sidecar_is_dirty(old) or old["c3"] or active_gate_is_present(old))),
            hx(new_result), hx(new["c3"]), int(bool(queued_sidecar_is_dirty(new) or new["c3"] or active_gate_is_present(new))),
            hx(new.get("drop_contact", 0)), hx(new.get("drop_hit_kind", 0xFF)),
            hx(new.get("drop_control_reason", 0)), hx(new["cf"]),
        ])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
