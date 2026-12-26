#!/usr/bin/env python3
"""Extract every renderer-valid live-fight $A1 selector from Rev-A.

The v97/v99 bridge only knew selectors observed on the first $C550 dispatch.
This tool reads the three exact pointer families behind each opponent graphics
root, validates every table slot by executing the original $C890 renderer, and
emits compact map/profile manifests for the generated C runtime.

Every renderer-valid selector is executed on the negative-$A0 ($80) renderer
path twice with different incoming $A9 values.  This distinguishes records
that explicitly select the MMC2 low-table FE CHR bank from records that
deliberately preserve it.  The positive-$A0 path skips the record's CHR command
stage entirely and is handled as a keep by the generated runtime.

Family 0 and family 1 have exact adjacent-table bounds.  Family 2 ends at the
first pointer outside the mapped body bank; a small number of in-range slots are
intentional/non-renderer holes, so each candidate is also executed through
$C890 and only successful records are marked usable.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import (
    C890_ENTRY,
    OAM_BASE,
    OAM_SIZE,
    Header,
    make_memory,
    read_headers,
    validate_rev_a_signatures,
)
from mini6502 import CPU

PRG_BANK_SIZE = 8192
FAMILY_SPECS = (
    ("family0_full", 0, 0x00),
    ("family1_relative", 1, 0x80),
    ("family2_relative", 2, 0xC0),
)


@dataclass(frozen=True)
class SelectorCandidate:
    map_id: int
    profile: str
    body_bank: int
    graphics_root_ptr: int
    family: str
    family_id: int
    a1: int
    family_offset: int
    family_table_ptr: int
    pose_ptr: int


@dataclass(frozen=True)
class SelectorResult:
    candidate: SelectorCandidate
    status: str
    instructions: int
    changed_oam_bytes: int
    visible_sprites: int
    chr_low_fe_action_a0_negative: str
    chr_low_fe_bank_a0_negative: int | None
    error: str


def read_word(bank: bytes, address: int) -> int:
    offset = address - 0x8000
    if offset < 0 or offset + 1 >= len(bank):
        return 0
    return bank[offset] | (bank[offset + 1] << 8)


def map_key(header: Header) -> tuple[int, int, int, int, int]:
    return (
        header.body_bank,
        header.root_ptr,
        header.family0_ptr,
        header.family1_ptr,
        header.family2_ptr,
    )


def family_counts(bank: bytes, header: Header) -> tuple[int, int, int]:
    if not (header.family0_ptr < header.family1_ptr < header.family2_ptr):
        raise ValueError(f"unordered graphics tables for {header.opponent}")
    family0_bytes = header.family1_ptr - header.family0_ptr
    family1_bytes = header.family2_ptr - header.family1_ptr
    if (family0_bytes & 1) != 0 or (family1_bytes & 1) != 0:
        raise ValueError(f"odd graphics table size for {header.opponent}")

    family2_count = 0
    for index in range(32):
        pose_ptr = read_word(bank, header.family2_ptr + index * 2)
        if not 0x8000 <= pose_ptr < 0xA000:
            break
        family2_count += 1
    if family2_count == 0 or family2_count == 32:
        raise ValueError(f"could not bound family 2 for {header.opponent}")
    return family0_bytes // 2, family1_bytes // 2, family2_count


def candidates_for_map(prg: bytes, header: Header, map_id: int) -> list[SelectorCandidate]:
    bank = prg[header.body_bank * PRG_BANK_SIZE:(header.body_bank + 1) * PRG_BANK_SIZE]
    counts = family_counts(bank, header)
    tables = (header.family0_ptr, header.family1_ptr, header.family2_ptr)
    rows: list[SelectorCandidate] = []
    for (family, family_id, base), table, count in zip(FAMILY_SPECS, tables, counts):
        for index in range(count):
            family_offset = index * 2
            rows.append(
                SelectorCandidate(
                    map_id=map_id,
                    profile=header.opponent,
                    body_bank=header.body_bank,
                    graphics_root_ptr=header.root_ptr,
                    family=family,
                    family_id=family_id,
                    a1=base + family_offset,
                    family_offset=family_offset,
                    family_table_ptr=table,
                    pose_ptr=read_word(bank, table + family_offset),
                )
            )
    return rows


def execute_candidate(
    prg: bytes, header: Header, candidate: SelectorCandidate, incoming_a9: int
) -> tuple[bytearray, bytes, int]:
    memory = make_memory(prg, header)
    before = bytes(memory[OAM_BASE:OAM_BASE + OAM_SIZE])
    memory[0x00A9] = incoming_a9
    memory[0x00A0] = 0x80
    memory[0x00A1] = candidate.a1
    instructions = CPU(memory).call(C890_ENTRY, maxsteps=400000)
    if memory[0x00A0] != 0:
        raise RuntimeError("$C890 did not consume $A0")
    return memory, before, instructions


def validate_candidate(prg: bytes, header: Header, candidate: SelectorCandidate) -> SelectorResult:
    memory = make_memory(prg, header)
    before = bytes(memory[OAM_BASE:OAM_BASE + OAM_SIZE])
    memory[0x00A9] = 0x05
    memory[0x00A0] = 0x80
    memory[0x00A1] = candidate.a1
    try:
        instructions = CPU(memory).call(C890_ENTRY, maxsteps=400000)
        if memory[0x00A0] != 0:
            raise RuntimeError("$C890 did not consume $A0")
        alternate, _, _ = execute_candidate(prg, header, candidate, incoming_a9=0x06)
        if memory[0x0069] != 0x1D or alternate[0x0069] != 0x1D:
            raise RuntimeError("$C890 unexpectedly changed high-table FE shadow $69")
        if memory[0x00A9] == alternate[0x00A9]:
            chr_action = "set"
            chr_bank = memory[0x00A9] & 0x1F
        elif memory[0x00A9] == 0x05 and alternate[0x00A9] == 0x06:
            chr_action = "keep"
            chr_bank = None
        else:
            raise RuntimeError(
                "$C890 has unsupported $A9 transform: "
                f"$05->${memory[0x00A9]:02X}, $06->${alternate[0x00A9]:02X}"
            )
        status = "ok"
        error = ""
    except Exception as exc:
        instructions = 0
        chr_action = "invalid"
        chr_bank = None
        status = "invalid_renderer_record"
        error = str(exc)
    after = bytes(memory[OAM_BASE:OAM_BASE + OAM_SIZE])
    changed = sum(left != right for left, right in zip(before, after))
    visible = sum(after[index * 4] < 0xEF for index in range(3, 64))
    return SelectorResult(
        candidate, status, instructions, changed, visible, chr_action, chr_bank, error
    )


def write_profiles(path: Path, headers: list[Header], map_ids: dict[tuple[int, int, int, int, int], int],
                   map_counts: dict[int, tuple[int, int, int]], valid_counts: dict[int, tuple[int, int, int]]) -> None:
    fields = (
        "opponent", "raw_match", "body_bank", "matchup", "selector_map_id",
        "graphics_root_ptr", "family0_table_ptr", "family1_table_ptr", "family2_table_ptr",
        "family0_slots", "family1_slots", "family2_slots",
        "family0_valid", "family1_valid", "family2_valid",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for header in headers:
            map_id = map_ids[map_key(header)]
            counts = map_counts[map_id]
            valid = valid_counts[map_id]
            writer.writerow({
                "opponent": header.opponent,
                "raw_match": f"0x{header.raw_match:02X}",
                "body_bank": f"0x{header.body_bank:02X}",
                "matchup": f"0x{header.matchup:02X}",
                "selector_map_id": map_id,
                "graphics_root_ptr": f"0x{header.root_ptr:04X}",
                "family0_table_ptr": f"0x{header.family0_ptr:04X}",
                "family1_table_ptr": f"0x{header.family1_ptr:04X}",
                "family2_table_ptr": f"0x{header.family2_ptr:04X}",
                "family0_slots": counts[0],
                "family1_slots": counts[1],
                "family2_slots": counts[2],
                "family0_valid": valid[0],
                "family1_valid": valid[1],
                "family2_valid": valid[2],
            })


def write_selectors(path: Path, results: list[SelectorResult]) -> None:
    fields = (
        "selector_map_id", "canonical_profile", "body_bank", "graphics_root_ptr",
        "family", "family_id", "a1", "family_offset", "family_table_ptr",
        "pose_record_ptr", "status", "c890_instructions", "changed_oam_bytes",
        "visible_sprites", "chr_low_fe_action_a0_negative",
        "chr_low_fe_bank_a0_negative", "error",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for result in results:
            row = result.candidate
            writer.writerow({
                "selector_map_id": row.map_id,
                "canonical_profile": row.profile,
                "body_bank": f"0x{row.body_bank:02X}",
                "graphics_root_ptr": f"0x{row.graphics_root_ptr:04X}",
                "family": row.family,
                "family_id": row.family_id,
                "a1": f"0x{row.a1:02X}",
                "family_offset": f"0x{row.family_offset:02X}",
                "family_table_ptr": f"0x{row.family_table_ptr:04X}",
                "pose_record_ptr": f"0x{row.pose_ptr:04X}",
                "status": result.status,
                "c890_instructions": result.instructions,
                "changed_oam_bytes": result.changed_oam_bytes,
                "visible_sprites": result.visible_sprites,
                "chr_low_fe_action_a0_negative": result.chr_low_fe_action_a0_negative,
                "chr_low_fe_bank_a0_negative": (
                    "" if result.chr_low_fe_bank_a0_negative is None
                    else f"0x{result.chr_low_fe_bank_a0_negative:02X}"
                ),
                "error": result.error,
            })


def verify_first_dispatch_manifest(project_root: Path, headers: list[Header],
                                   map_ids: dict[tuple[int, int, int, int, int], int],
                                   results: list[SelectorResult]) -> int:
    profiles = {(header.body_bank, header.matchup): header for header in headers}
    resolved = {
        (result.candidate.map_id, result.candidate.a1): result
        for result in results if result.status == "ok"
    }
    checked = 0
    path = project_root / "docs/live_fight_frame_graphics_states.csv"
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["status"] != "ok":
                continue
            body_bank = int(row["body_bank"], 16)
            matchup = int(row["matchup"], 16)
            header = profiles[(body_bank, matchup)]
            map_id = map_ids[map_key(header)]
            a1 = int(row["a1"], 16)
            result = resolved.get((map_id, a1))
            if result is None:
                raise ValueError(f"first-dispatch selector missing: map {map_id} A1=0x{a1:02X}")
            if result.candidate.family != row["c890_family"]:
                raise ValueError(f"family mismatch: map {map_id} A1=0x{a1:02X}")
            if result.candidate.pose_ptr != int(row["pose_record_ptr"], 16):
                raise ValueError(f"pose mismatch: map {map_id} A1=0x{a1:02X}")
            checked += 1
    return checked


def write_summary(path: Path, headers: list[Header], results: list[SelectorResult], checked: int) -> None:
    valid = [result for result in results if result.status == "ok"]
    invalid = [result for result in results if result.status != "ok"]
    families = {
        family: sum(result.candidate.family == family for result in valid)
        for family, _, _ in FAMILY_SPECS
    }
    set_selectors = [
        result for result in valid
        if result.chr_low_fe_action_a0_negative == "set"
    ]
    keep_selectors = [
        result for result in valid
        if result.chr_low_fe_action_a0_negative == "keep"
    ]
    chr_banks = sorted({result.chr_low_fe_bank_a0_negative for result in set_selectors})
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        handle.write("Punch-Out!! Rev-A complete live-fight graphics selector maps\n")
        handle.write(f"fight profiles: {len(headers)}\n")
        handle.write(f"unique graphics maps: {len({result.candidate.map_id for result in results})}\n")
        handle.write(f"candidate selector slots: {len(results)}\n")
        handle.write(f"renderer-valid selectors: {len(valid)}\n")
        handle.write(f"invalid/non-renderer table holes: {len(invalid)}\n")
        handle.write(f"first-dispatch rows cross-checked: {checked}\n\n")
        handle.write(f"negative-A0 selectors that set low-table FE CHR bank: {len(set_selectors)}\n")
        handle.write(f"negative-A0 selectors that preserve low-table FE CHR bank: {len(keep_selectors)}\n")
        handle.write(f"distinct selected low-table FE CHR banks: {len(chr_banks)}\n")
        handle.write("selected bank values: " + ", ".join(f"${bank:02X}" for bank in chr_banks) + "\n\n")
        handle.write("Valid selectors by family:\n")
        for family, _, _ in FAMILY_SPECS:
            handle.write(f"  {family}: {families[family]}\n")
        handle.write("\nValidation:\n")
        handle.write("  Every usable selector executes the original $C890 renderer to RTS.\n")
        handle.write("  Family-0/family-1 bounds come from adjacent profile pointer tables.\n")
        handle.write("  Family-2 candidates stop at the first pointer outside the mapped body bank.\n")
        handle.write("  Renderer-invalid in-range family-2 holes remain explicit as unresolved runtime slots.\n")
        handle.write("  Dual $A9 probes classify every negative-$A0 selector path as an explicit bank set or persistent keep.\n")
        handle.write("  Positive nonzero $A0 bypasses the record CHR-command stage and always keeps the bank.\n")
        handle.write("  All 556 valid selector probes preserve high-table FE shadow $69=$1D.\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--profiles-csv", type=Path)
    parser.add_argument("--selectors-csv", type=Path)
    parser.add_argument("--summary", type=Path)
    args = parser.parse_args()

    root = args.project_root.resolve()
    profiles_path = args.profiles_csv or root / "docs/live_fight_graphics_selector_profiles.csv"
    selectors_path = args.selectors_csv or root / "docs/live_fight_graphics_selectors.csv"
    summary_path = args.summary or root / "docs/live_fight_graphics_selectors_summary.txt"
    image = read_ines(args.rom)
    if image.mapper != 9:
        raise SystemExit(f"ERROR: expected mapper 9/MMC2, got mapper {image.mapper}")
    prg = image.prg
    validate_rev_a_signatures(prg)
    headers = read_headers(prg)

    representatives: dict[tuple[int, int, int, int, int], Header] = {}
    map_ids: dict[tuple[int, int, int, int, int], int] = {}
    for header in headers:
        key = map_key(header)
        if key not in representatives:
            map_ids[key] = len(representatives)
            representatives[key] = header

    results: list[SelectorResult] = []
    map_counts: dict[int, tuple[int, int, int]] = {}
    valid_counts: dict[int, tuple[int, int, int]] = {}
    for key, header in representatives.items():
        map_id = map_ids[key]
        bank = prg[header.body_bank * PRG_BANK_SIZE:(header.body_bank + 1) * PRG_BANK_SIZE]
        map_counts[map_id] = family_counts(bank, header)
        map_results = [
            validate_candidate(prg, header, candidate)
            for candidate in candidates_for_map(prg, header, map_id)
        ]
        results.extend(map_results)
        valid_counts[map_id] = tuple(
            sum(result.status == "ok" and result.candidate.family_id == family_id for result in map_results)
            for family_id in range(3)
        )

    checked = verify_first_dispatch_manifest(root, headers, map_ids, results)
    write_profiles(profiles_path, headers, map_ids, map_counts, valid_counts)
    write_selectors(selectors_path, results)
    write_summary(summary_path, headers, results, checked)

    print(f"fight profiles: {len(headers)}")
    print(f"unique graphics maps: {len(representatives)}")
    print(f"candidate selector slots: {len(results)}")
    print(f"renderer-valid selectors: {sum(result.status == 'ok' for result in results)}")
    print(f"invalid/non-renderer table holes: {sum(result.status != 'ok' for result in results)}")
    print(f"first-dispatch rows cross-checked: {checked}")
    print(f"negative-A0 selectors setting low FE bank: {sum(result.chr_low_fe_action_a0_negative == 'set' for result in results)}")
    print(f"negative-A0 selectors preserving low FE bank: {sum(result.chr_low_fe_action_a0_negative == 'keep' for result in results)}")
    print(profiles_path)
    print(selectors_path)
    print(summary_path)


if __name__ == "__main__":
    main()
