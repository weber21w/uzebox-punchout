#!/usr/bin/env python3
"""Trace v85 queued $B457 payload-metadata coherence validation.

v84 validated only queued_contact_byte at completion. A known contact byte could
therefore complete even if pending, queued_hit_kind, or queued_control_reason no
longer described the same queued hit. v85 treats those fields as one payload and
clears inconsistent state before it can write freeze, selector, or FX output.
"""

import csv
import sys

WRITE36 = 0x02
BAD_METADATA_CLEAR = 0x18

BODY = 0x00
HEAD = 0x01
COUNTER = 0x02
STAR = 0x03

CTRL_BODY = 0x02
CTRL_HEAD = 0x03
CTRL_COUNTER = 0x04
CTRL_STAR = 0x05

CONTACT_FOR_KIND = {
    BODY: 0x20,
    HEAD: 0x10,
    COUNTER: 0x60,
    STAR: 0x30,
}
CONTROL_FOR_KIND = {
    BODY: CTRL_BODY,
    HEAD: CTRL_HEAD,
    COUNTER: CTRL_COUNTER,
    STAR: CTRL_STAR,
}


def freeze_from_contact(contact: int) -> int:
    e0 = (contact & 0x30) >> 3
    out = e0 + (e0 >> 1)
    return out if out != 0 else 1


def complete_v84(state: dict[str, int]) -> int:
    # v84 accepts every known contact byte, regardless of sidecar coherence.
    contact = state["queued_contact"]
    state["freeze"] = freeze_from_contact(contact)
    state["flags36"] = 0x02
    state["fx"] = 0x48
    state["last_contact"] = contact
    state["last_hit_kind"] = state["queued_hit_kind"]
    state["last_control_reason"] = state["queued_control_reason"]
    state["pending"] = 0
    state["queued_contact"] = 0
    state["queued_hit_kind"] = 0xFF
    state["queued_control_reason"] = 0
    return WRITE36


def metadata_is_coherent(state: dict[str, int]) -> bool:
    kind = state["queued_hit_kind"]
    return (
        state["pending"] != 0
        and kind in CONTACT_FOR_KIND
        and CONTACT_FOR_KIND[kind] == state["queued_contact"]
        and CONTROL_FOR_KIND[kind] == state["queued_control_reason"]
    )


def complete_v85(state: dict[str, int]) -> int:
    if not metadata_is_coherent(state):
        state["drop_contact"] = state["queued_contact"]
        state["drop_hit_kind"] = state["queued_hit_kind"]
        state["drop_control_reason"] = state["queued_control_reason"]
        state["pending"] = 0
        state["queued_contact"] = 0
        state["queued_hit_kind"] = 0xFF
        state["queued_control_reason"] = 0
        state["freeze"] = 0
        state["flags36"] = 0
        state["fx"] = 0
        return BAD_METADATA_CLEAR
    return complete_v84(state)


def fmt(state: dict[str, int], key: str, default: int = 0) -> str:
    return f"{state.get(key, default):02X}"


def main() -> int:
    cases = [
        ("valid_body", 1, 0x20, BODY, CTRL_BODY),
        ("contact_kind_mismatch", 1, 0x10, BODY, CTRL_BODY),
        ("control_reason_mismatch", 1, 0x20, BODY, CTRL_HEAD),
        ("missing_pending_owner", 0, 0x20, BODY, CTRL_BODY),
        ("bad_hit_kind_sidecar", 1, 0x20, 0xFF, CTRL_BODY),
    ]

    writer = csv.writer(sys.stdout)
    writer.writerow([
        "case",
        "pending",
        "queued_contact",
        "queued_hit_kind",
        "queued_control_reason",
        "v84_result",
        "v84_freeze",
        "v84_flags36",
        "v84_fx",
        "v84_last_hit_kind",
        "v84_last_control_reason",
        "v85_result",
        "v85_freeze",
        "v85_flags36",
        "v85_fx",
        "v85_drop_contact",
        "v85_drop_hit_kind",
        "v85_drop_control_reason",
    ])

    for name, pending, contact, kind, control in cases:
        initial = {
            "pending": pending,
            "queued_contact": contact,
            "queued_hit_kind": kind,
            "queued_control_reason": control,
        }
        old = dict(initial)
        new = dict(initial)
        old_result = complete_v84(old)
        new_result = complete_v85(new)
        writer.writerow([
            name,
            f"{pending:02X}",
            f"{contact:02X}",
            f"{kind:02X}",
            f"{control:02X}",
            f"{old_result:02X}",
            fmt(old, "freeze"),
            fmt(old, "flags36"),
            fmt(old, "fx"),
            fmt(old, "last_hit_kind", 0xFF),
            fmt(old, "last_control_reason"),
            f"{new_result:02X}",
            fmt(new, "freeze"),
            fmt(new, "flags36"),
            fmt(new, "fx"),
            fmt(new, "drop_contact"),
            fmt(new, "drop_hit_kind", 0xFF),
            fmt(new, "drop_control_reason"),
        ])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
