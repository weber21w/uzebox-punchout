#!/usr/bin/env python3
"""Trace v84 $B457 orphan queued-payload cleanup.

v83 could leave a queued $B457 VM sidecar behind when the RAM gate bytes were
already idle.  A later QueueMacHit() could either drop forever on pending=1, or
silently overwrite payload-only metadata.  v84 treats that as malformed orphan
state, clears it, and records the incoming request in the drop sidecar instead
of accepting it in the same call.
"""

import csv
import sys

WAIT = 0x01
BUSY_DROP = 0x0E
ORPHAN_CLEAR = 0x17
PENDING_CLEAR = 0x0A
IDLE = 0x00

CONTACT = {
    "body": 0x20,
    "head": 0x10,
    "counter": 0x60,
    "star": 0x30,
}


def gate_busy(ram: dict[str, int]) -> bool:
    return (
        ram.get("03C3", 0) != 0
        or (ram.get("D5", 0) & 0x80) != 0
        or (ram.get("D7", 0) & 0x80) != 0
    )


def sidecar_dirty(ram: dict[str, int]) -> bool:
    return (
        ram.get("pending", 0) != 0
        or ram.get("queued_contact_byte", 0) != 0
        or ram.get("queued_hit_kind", 0xFF) != 0xFF
        or ram.get("queued_control_reason", 0) != 0
    )


def orphan(ram: dict[str, int]) -> bool:
    return sidecar_dirty(ram) and not gate_busy(ram)


def arm(ram: dict[str, int], contact_byte: int) -> None:
    ram["CF"] = 0x01
    ram["D5"] = 0x80
    ram["D7"] = 0x80
    ram["C1"] = 0x99
    ram["03C1"] = 0x00
    ram["03C3"] = 0x01
    ram["03C4"] = 0x01
    ram["05D2"] = 0x01
    ram["pending"] = 1
    ram["queued_contact_byte"] = contact_byte
    ram["queued_hit_kind"] = 0
    ram["queued_control_reason"] = 1
    ram["result"] = WAIT


def clear_payload_and_ram(ram: dict[str, int]) -> None:
    for key in ["CF", "D5", "D7", "C1", "03C1", "03C3", "03C4", "05D2"]:
        ram[key] = 0
    ram["pending"] = 0
    ram["queued_contact_byte"] = 0
    ram["queued_hit_kind"] = 0xFF
    ram["queued_control_reason"] = 0


def setup(state: str) -> dict[str, int]:
    ram = {
        "pending": 0,
        "queued_contact_byte": 0,
        "queued_hit_kind": 0xFF,
        "queued_control_reason": 0,
        "CF": 0,
        "D5": 0,
        "D7": 0,
        "C1": 0,
        "03C1": 0,
        "03C3": 0,
        "03C4": 0,
        "05D2": 0,
        "last_drop_contact": 0,
        "result": IDLE,
    }
    if state == "pending_flag_orphan":
        ram["pending"] = 1
        ram["queued_contact_byte"] = CONTACT["body"]
        ram["queued_hit_kind"] = 0
        ram["queued_control_reason"] = 1
    elif state == "payload_only_orphan":
        ram["queued_contact_byte"] = CONTACT["body"]
        ram["queued_hit_kind"] = 0
        ram["queued_control_reason"] = 1
    elif state == "live_gate_busy":
        arm(ram, CONTACT["body"])
    elif state == "idle":
        pass
    else:
        raise ValueError(state)
    return ram


def queue_v83(ram: dict[str, int], contact_byte: int) -> None:
    busy = ram.get("pending", 0) != 0 or gate_busy(ram)
    if busy:
        ram["last_drop_contact"] = contact_byte
        ram["result"] = BUSY_DROP
        return
    arm(ram, contact_byte)


def queue_v84(ram: dict[str, int], contact_byte: int) -> None:
    if orphan(ram):
        ram["last_drop_contact"] = contact_byte
        clear_payload_and_ram(ram)
        ram["result"] = ORPHAN_CLEAR
        return
    if sidecar_dirty(ram) or gate_busy(ram):
        ram["last_drop_contact"] = contact_byte
        ram["result"] = BUSY_DROP
        return
    arm(ram, contact_byte)


def clear_pending_v83(ram: dict[str, int]) -> None:
    armed = (
        ram.get("pending", 0) != 0
        or ram.get("CF", 0) != 0
        or ram.get("D5", 0) != 0
        or ram.get("D7", 0) != 0
        or ram.get("C1", 0) != 0
        or ram.get("03C1", 0) != 0
        or ram.get("03C3", 0) != 0
        or ram.get("03C4", 0) != 0
        or ram.get("05D2", 0) != 0
    )
    if not armed:
        ram["result"] = IDLE
        return
    clear_payload_and_ram(ram)
    ram["result"] = PENDING_CLEAR


def clear_pending_v84(ram: dict[str, int]) -> None:
    armed = sidecar_dirty(ram) or any(ram.get(k, 0) for k in ["CF", "D5", "D7", "C1", "03C1", "03C3", "03C4", "05D2"])
    if not armed:
        ram["result"] = IDLE
        return
    was_orphan = orphan(ram)
    clear_payload_and_ram(ram)
    ram["result"] = ORPHAN_CLEAR if was_orphan else PENDING_CLEAR


def fmt(ram: dict[str, int], key: str) -> str:
    return f"{ram.get(key, 0) & 0xFF:02X}"


def run_queue_case(state: str, incoming: str) -> list[str]:
    before = setup(state)
    v83 = setup(state)
    v84 = setup(state)
    queue_v83(v83, CONTACT[incoming])
    queue_v84(v84, CONTACT[incoming])
    return [
        f"queue_{state}",
        state,
        incoming,
        "yes" if orphan(before) else "no",
        f"{v83.get('result', 0):02X}", fmt(v83, "queued_contact_byte"), fmt(v83, "pending"), fmt(v83, "CF"), fmt(v83, "03C3"), fmt(v83, "last_drop_contact"),
        f"{v84.get('result', 0):02X}", fmt(v84, "queued_contact_byte"), fmt(v84, "pending"), fmt(v84, "CF"), fmt(v84, "03C3"), fmt(v84, "last_drop_contact"),
    ]


def run_clear_case(state: str) -> list[str]:
    before = setup(state)
    v83 = setup(state)
    v84 = setup(state)
    clear_pending_v83(v83)
    clear_pending_v84(v84)
    return [
        f"clear_{state}",
        state,
        "none",
        "yes" if orphan(before) else "no",
        f"{v83.get('result', 0):02X}", fmt(v83, "queued_contact_byte"), fmt(v83, "pending"), fmt(v83, "CF"), fmt(v83, "03C3"), fmt(v83, "last_drop_contact"),
        f"{v84.get('result', 0):02X}", fmt(v84, "queued_contact_byte"), fmt(v84, "pending"), fmt(v84, "CF"), fmt(v84, "03C3"), fmt(v84, "last_drop_contact"),
    ]


def main() -> int:
    writer = csv.writer(sys.stdout)
    writer.writerow([
        "case",
        "initial_state",
        "incoming_hit",
        "orphan_before",
        "v83_result",
        "v83_queued_contact",
        "v83_pending",
        "v83_cf",
        "v83_03c3",
        "v83_drop_contact",
        "v84_result",
        "v84_queued_contact",
        "v84_pending",
        "v84_cf",
        "v84_03c3",
        "v84_drop_contact",
    ])
    for state in ["pending_flag_orphan", "payload_only_orphan", "live_gate_busy", "idle"]:
        writer.writerow(run_queue_case(state, "head"))
    for state in ["payload_only_orphan", "pending_flag_orphan", "idle"]:
        writer.writerow(run_clear_case(state))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
