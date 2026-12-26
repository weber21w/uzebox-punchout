#!/usr/bin/env python3
"""Extract ordered Rev-A $C550 command and persistent $C890 OAM sequences.

Each proven frame-code binding starts from the documented fight reset/profile
baseline.  The original $C550 dispatcher is then called repeatedly, and every
graphics-writing command is immediately expanded by the original $C890
renderer against the OAM left by the preceding command.  A trace completes at
the first repeated ($94/$95, $93) command cursor, which captures one reachable
control-flow cycle without inventing elapsed-frame timing.

The persistent state also includes the MMC2 low/high pattern-table FE shadows
at $A9/$69.  On the negative-$A0 path $C890 can explicitly replace $A9 or leave
it untouched; positive nonzero $A0 bypasses that record-command stage.  Each
ordered row records the before/after bank and the resolved set/keep action.

Some commands branch on live combat RAM that is intentionally zero in this
baseline.  Such paths are retained as explicit baseline-state-dependent stops;
partial renderer writes from a failing command are never committed as states.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import (
    C550_ENTRY,
    C890_ENTRY,
    OAM_BASE,
    OAM_SIZE,
    Binding,
    Header,
    call_dispatch_routine,
    le16,
    load_bindings,
    make_memory,
    read_headers,
    resolve_pose,
    validate_rev_a_signatures,
)
from mini6502 import CPU

MAX_DISPATCHES = 256


@dataclass
class DispatchRow:
    binding: Binding
    header: Header
    dispatch_index: int
    command_stream_ptr: int
    command_pc93: int
    command_address: int
    command_byte: int
    status: str
    c550_instructions: int | None = None
    c890_instructions: int | None = None
    next_stream_ptr: int = 0
    next_pc93: int = 0
    delay92: int = 0
    a0: int = 0
    a1: int = 0
    b0: int = 0
    b1: int = 0
    family: str = ""
    family_selector: int = 0
    family_table_ptr: int = 0
    pose_ptr: int = 0
    selector_map_status: str = ""
    chr_low_fe_before: int = 0x05
    chr_low_fe_after: int = 0x05
    chr_low_fe_action: str = ""
    chr_high_fe_after: int = 0x1D
    oam_state_id: int = 0
    changed_oam_bytes: int = 0
    visible_sprites: int = 0
    error: str = ""


@dataclass
class SequenceRow:
    binding: Binding
    header: Header
    status: str
    dispatch_count: int
    graphics_update_count: int
    unique_oam_state_count: int
    control_cycle_start_dispatch: int | None
    repeated_stream_ptr: int | None
    repeated_pc93: int | None
    error: str = ""


class OamRegistry:
    def __init__(self, reset_oam: bytes, chr_low_fe: int, chr_high_fe: int):
        reset = (reset_oam, chr_low_fe, chr_high_fe)
        self._ids: dict[tuple[bytes, int, int], int] = {reset: 0}
        self.states: list[tuple[bytes, int, int]] = [reset]

    def intern(self, oam: bytes, chr_low_fe: int, chr_high_fe: int) -> int:
        state = (oam, chr_low_fe, chr_high_fe)
        state_id = self._ids.get(state)
        if state_id is not None:
            return state_id
        state_id = len(self.states)
        self._ids[state] = state_id
        self.states.append(state)
        return state_id


def hx(value: int, width: int) -> str:
    return f"0x{value:0{width}X}"


def visible_sprite_count(oam: bytes) -> int:
    count = 0
    for index in range(3, 64):
        y_raw = oam[index * 4]
        y = (y_raw + 1) & 0xFF
        if y_raw < 0xEF and y < 240:
            count += 1
    return count


def load_selector_metadata(
    project_root: Path,
) -> dict[tuple[int, int, int], tuple[str, str, int | None]]:
    docs = project_root / "docs"
    with (docs / "live_fight_graphics_selector_profiles.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        profiles = list(csv.DictReader(handle))
    with (docs / "live_fight_graphics_selectors.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        selectors = list(csv.DictReader(handle))
    profile_maps = {
        (int(row["body_bank"], 16), int(row["matchup"], 16)): int(row["selector_map_id"])
        for row in profiles
    }
    map_selectors = {
        (int(row["selector_map_id"]), int(row["a1"], 16)): row
        for row in selectors
    }
    result: dict[tuple[int, int, int], tuple[str, str, int | None]] = {}
    for profile, map_id in profile_maps.items():
        for a1 in range(0, 256, 2):
            selector = map_selectors.get((map_id, a1))
            if selector is not None and selector["status"] == "ok":
                action = selector["chr_low_fe_action_a0_negative"]
                bank = (
                    int(selector["chr_low_fe_bank_a0_negative"], 16)
                    if action == "set" else None
                )
                result[(profile[0], profile[1], a1)] = ("validated", action, bank)
            elif selector is not None:
                result[(profile[0], profile[1], a1)] = (
                    "invalid_profile_slot", "invalid", None
                )
            else:
                result[(profile[0], profile[1], a1)] = (
                    "out_of_profile_map", "invalid", None
                )
    return result


def trace_binding(
    prg: bytes,
    header: Header,
    binding: Binding,
    registry: OamRegistry,
    selector_metadata: dict[tuple[int, int, int], tuple[str, str, int | None]],
) -> tuple[list[DispatchRow], SequenceRow]:
    memory = make_memory(prg, header)
    memory[0x0094] = binding.stream_ptr & 0xFF
    memory[0x0095] = binding.stream_ptr >> 8
    memory[0x0093] = 0

    rows: list[DispatchRow] = []
    seen_cursors: dict[tuple[int, int], int] = {}
    sequence_state_ids = {0}
    graphics_updates = 0

    for dispatch_index in range(MAX_DISPATCHES):
        stream_ptr = le16(memory, 0x0094)
        pc93 = memory[0x0093]
        cursor = (stream_ptr, pc93)
        if cursor in seen_cursors:
            return rows, SequenceRow(
                binding, header, "complete_control_cycle", len(rows), graphics_updates,
                len(sequence_state_ids), seen_cursors[cursor], stream_ptr, pc93,
            )
        seen_cursors[cursor] = dispatch_index
        command_address = (stream_ptr + pc93) & 0xFFFF
        current_oam = bytes(memory[OAM_BASE:OAM_BASE + OAM_SIZE])
        current_low_fe = memory[0x00A9]
        current_high_fe = memory[0x0069]
        row = DispatchRow(
            binding=binding,
            header=header,
            dispatch_index=dispatch_index,
            command_stream_ptr=stream_ptr,
            command_pc93=pc93,
            command_address=command_address,
            command_byte=memory[command_address],
            status="no_graphics_write",
            oam_state_id=registry.intern(current_oam, current_low_fe, current_high_fe),
            visible_sprites=visible_sprite_count(current_oam),
            chr_low_fe_before=current_low_fe,
            chr_low_fe_after=current_low_fe,
            chr_high_fe_after=current_high_fe,
        )
        before_oam = current_oam
        try:
            row.c550_instructions = call_dispatch_routine(memory, C550_ENTRY)
        except Exception as exc:
            row.status = "baseline_state_dependent_stop"
            row.error = f"$C550: {exc}"
            row.next_stream_ptr = le16(memory, 0x0094)
            row.next_pc93 = memory[0x0093]
            row.delay92 = memory[0x0092]
            row.a0, row.a1 = memory[0x00A0], memory[0x00A1]
            row.b0, row.b1 = memory[0x00B0], memory[0x00B1]
            rows.append(row)
            return rows, SequenceRow(
                binding, header, "baseline_state_dependent_stop", len(rows),
                graphics_updates, len(sequence_state_ids), None, None, None, row.error,
            )

        row.next_stream_ptr = le16(memory, 0x0094)
        row.next_pc93 = memory[0x0093]
        row.delay92 = memory[0x0092]
        row.a0, row.a1 = memory[0x00A0], memory[0x00A1]
        row.b0, row.b1 = memory[0x00B0], memory[0x00B1]
        row.family, row.family_selector, row.family_table_ptr, row.pose_ptr = resolve_pose(
            memory, header, row.a0, row.a1
        )
        if row.a0 != 0:
            metadata = selector_metadata.get(
                (header.body_bank, header.matchup, row.a1),
                ("out_of_profile_map", "invalid", None),
            )
            row.selector_map_status = metadata[0]
            row.chr_low_fe_action = (
                metadata[1] if (row.a0 & 0x80) != 0 else "keep"
            )

        if row.a0 != 0:
            try:
                row.c890_instructions = CPU(memory).call(C890_ENTRY, maxsteps=400000)
            except Exception as exc:
                row.status = "baseline_state_dependent_stop"
                row.error = f"$C890: {exc}"
                # The renderer may have written a partial, invalid OAM result.
                # Restore the last committed state before recording the stop.
                memory[OAM_BASE:OAM_BASE + OAM_SIZE] = before_oam
                memory[0x00A9] = row.chr_low_fe_before
                memory[0x0069] = row.chr_high_fe_after
                row.chr_low_fe_after = row.chr_low_fe_before
                row.chr_low_fe_action = "invalid_stop"
                row.oam_state_id = registry.intern(
                    before_oam, row.chr_low_fe_before, row.chr_high_fe_after
                )
                row.visible_sprites = visible_sprite_count(before_oam)
                rows.append(row)
                return rows, SequenceRow(
                    binding, header, "baseline_state_dependent_stop", len(rows),
                    graphics_updates, len(sequence_state_ids), None, None, None, row.error,
                )

            after_oam = bytes(memory[OAM_BASE:OAM_BASE + OAM_SIZE])
            row.chr_low_fe_after = memory[0x00A9]
            row.chr_high_fe_after = memory[0x0069]
            if row.chr_high_fe_after != 0x1D:
                raise ValueError(
                    f"$C890 unexpectedly changed high-table FE shadow to "
                    f"${row.chr_high_fe_after:02X}"
                )
            if row.selector_map_status == "validated":
                expected_action = row.chr_low_fe_action
                expected_bank = metadata[2] if expected_action == "set" else None
                if expected_action == "keep" and row.chr_low_fe_after != row.chr_low_fe_before:
                    raise ValueError(
                        f"selector keep mismatch: ${row.chr_low_fe_before:02X}->"
                        f"${row.chr_low_fe_after:02X}"
                    )
                if expected_action == "set" and (
                    expected_bank is None
                    or (row.chr_low_fe_after & 0x1F) != expected_bank
                ):
                    raise ValueError(
                        f"selector bank mismatch for {header.opponent} "
                        f"A0=${row.a0:02X} A1=${row.a1:02X} "
                        f"B0=${row.b0:02X} B1=${row.b1:02X}: "
                        f"expected ${expected_bank or 0:02X}, "
                        f"got ${row.chr_low_fe_after & 0x1F:02X}"
                    )
            else:
                row.chr_low_fe_action = (
                    "unvalidated_keep"
                    if row.chr_low_fe_after == row.chr_low_fe_before
                    else "unvalidated_set"
                )
            row.status = "graphics_update"
            row.changed_oam_bytes = sum(a != b for a, b in zip(before_oam, after_oam))
            row.oam_state_id = registry.intern(
                after_oam, row.chr_low_fe_after, row.chr_high_fe_after
            )
            row.visible_sprites = visible_sprite_count(after_oam)
            sequence_state_ids.add(row.oam_state_id)
            graphics_updates += 1
        rows.append(row)

    error = f"no repeated command cursor within {MAX_DISPATCHES} dispatches"
    return rows, SequenceRow(
        binding, header, "dispatch_limit_stop", len(rows), graphics_updates,
        len(sequence_state_ids), None, None, None, error,
    )


def write_dispatches(rows: list[DispatchRow], path: Path) -> None:
    fields = (
        "opponent", "body_bank", "matchup", "frame_code", "stream_ptr", "binding_source",
        "dispatch_index", "command_stream_ptr", "command_pc_93", "command_address", "command_byte",
        "status", "c550_instructions", "c890_instructions", "next_stream_ptr", "next_pc_93",
        "delay_92", "a0", "a1", "b0", "b1", "c890_family",
        "family_selector_byte_offset", "family_table_ptr", "pose_record_ptr", "oam_state_id",
        "selector_map_status", "chr_low_fe_before", "chr_low_fe_after",
        "chr_low_fe_bank_mmc2", "chr_low_fe_action", "chr_high_fe_after",
        "chr_high_fe_bank_mmc2", "changed_oam_bytes", "visible_sprites_3_63", "error",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({
                "opponent": row.binding.opponent,
                "body_bank": hx(row.header.body_bank, 2),
                "matchup": hx(row.header.matchup, 2),
                "frame_code": hx(row.binding.frame_code, 2),
                "stream_ptr": hx(row.binding.stream_ptr, 4),
                "binding_source": row.binding.source,
                "dispatch_index": row.dispatch_index,
                "command_stream_ptr": hx(row.command_stream_ptr, 4),
                "command_pc_93": hx(row.command_pc93, 2),
                "command_address": hx(row.command_address, 4),
                "command_byte": hx(row.command_byte, 2),
                "status": row.status,
                "c550_instructions": "" if row.c550_instructions is None else row.c550_instructions,
                "c890_instructions": "" if row.c890_instructions is None else row.c890_instructions,
                "next_stream_ptr": hx(row.next_stream_ptr, 4),
                "next_pc_93": hx(row.next_pc93, 2),
                "delay_92": hx(row.delay92, 2),
                "a0": hx(row.a0, 2), "a1": hx(row.a1, 2),
                "b0": hx(row.b0, 2), "b1": hx(row.b1, 2),
                "c890_family": row.family,
                "family_selector_byte_offset": hx(row.family_selector, 2) if row.family else "",
                "family_table_ptr": hx(row.family_table_ptr, 4) if row.family_table_ptr else "",
                "pose_record_ptr": hx(row.pose_ptr, 4) if row.pose_ptr else "",
                "oam_state_id": row.oam_state_id,
                "selector_map_status": row.selector_map_status,
                "chr_low_fe_before": hx(row.chr_low_fe_before, 2),
                "chr_low_fe_after": hx(row.chr_low_fe_after, 2),
                "chr_low_fe_bank_mmc2": hx(row.chr_low_fe_after & 0x1F, 2),
                "chr_low_fe_action": row.chr_low_fe_action,
                "chr_high_fe_after": hx(row.chr_high_fe_after, 2),
                "chr_high_fe_bank_mmc2": hx(row.chr_high_fe_after & 0x1F, 2),
                "changed_oam_bytes": row.changed_oam_bytes,
                "visible_sprites_3_63": row.visible_sprites,
                "error": row.error,
            })


def write_sequences(rows: list[SequenceRow], path: Path) -> None:
    fields = (
        "opponent", "body_bank", "matchup", "frame_code", "stream_ptr", "binding_source",
        "status", "dispatch_count", "graphics_update_count", "unique_oam_state_count",
        "control_cycle_start_dispatch", "repeated_stream_ptr", "repeated_pc_93", "error",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({
                "opponent": row.binding.opponent,
                "body_bank": hx(row.header.body_bank, 2),
                "matchup": hx(row.header.matchup, 2),
                "frame_code": hx(row.binding.frame_code, 2),
                "stream_ptr": hx(row.binding.stream_ptr, 4),
                "binding_source": row.binding.source,
                "status": row.status,
                "dispatch_count": row.dispatch_count,
                "graphics_update_count": row.graphics_update_count,
                "unique_oam_state_count": row.unique_oam_state_count,
                "control_cycle_start_dispatch": "" if row.control_cycle_start_dispatch is None else row.control_cycle_start_dispatch,
                "repeated_stream_ptr": "" if row.repeated_stream_ptr is None else hx(row.repeated_stream_ptr, 4),
                "repeated_pc_93": "" if row.repeated_pc93 is None else hx(row.repeated_pc93, 2),
                "error": row.error,
            })


def write_states(states: list[tuple[bytes, int, int]], path: Path) -> None:
    fields = (
        "oam_state_id", "visible_sprites_3_63", "chr_low_fe_raw",
        "chr_low_fe_bank_mmc2", "chr_high_fe_raw", "chr_high_fe_bank_mmc2", "oam_hex",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for state_id, (oam, chr_low_fe, chr_high_fe) in enumerate(states):
            writer.writerow({
                "oam_state_id": state_id,
                "visible_sprites_3_63": visible_sprite_count(oam),
                "chr_low_fe_raw": hx(chr_low_fe, 2),
                "chr_low_fe_bank_mmc2": hx(chr_low_fe & 0x1F, 2),
                "chr_high_fe_raw": hx(chr_high_fe, 2),
                "chr_high_fe_bank_mmc2": hx(chr_high_fe & 0x1F, 2),
                "oam_hex": oam.hex().upper(),
            })


def write_summary(
    bindings: list[Binding],
    dispatches: list[DispatchRow],
    sequences: list[SequenceRow],
    states: list[tuple[bytes, int, int]],
    path: Path,
) -> None:
    updates = [row for row in dispatches if row.status == "graphics_update"]
    validated_updates = [row for row in updates if row.selector_map_status == "validated"]
    baseline_artifacts = [row for row in updates if row.selector_map_status != "validated"]
    chr_sets = [row for row in validated_updates if row.chr_low_fe_action == "set"]
    chr_keeps = [row for row in validated_updates if row.chr_low_fe_action == "keep"]
    chr_banks = sorted({row.chr_low_fe_after & 0x1F for row in validated_updates})
    complete = [row for row in sequences if row.status == "complete_control_cycle"]
    dependent = [row for row in sequences if row.status == "baseline_state_dependent_stop"]
    families: dict[str, int] = {}
    for row in updates:
        families[row.family] = families.get(row.family, 0) + 1
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        handle.write("Punch-Out!! Rev-A ordered live-fight stream/OAM extraction\n")
        handle.write(f"proven frame-code bindings: {len(bindings)}\n")
        handle.write(f"complete baseline command cycles: {len(complete)}\n")
        handle.write(f"baseline-state-dependent stops: {len(dependent)}\n")
        handle.write(f"ordered command dispatches: {len(dispatches)}\n")
        handle.write(f"graphics-writing dispatches: {len(updates)}\n")
        handle.write(f"selector-map-validated graphics-writing dispatches: {len(validated_updates)}\n")
        handle.write(f"baseline out-of-map renderer returns: {len(baseline_artifacts)}\n")
        handle.write(f"unique exact OAM + FE-bank states including reset: {len(states)}\n")
        handle.write(f"validated dispatches setting low-table FE CHR bank: {len(chr_sets)}\n")
        handle.write(f"validated dispatches preserving low-table FE CHR bank: {len(chr_keeps)}\n")
        handle.write(f"distinct validated low-table FE CHR banks: {len(chr_banks)}\n")
        handle.write("validated low-table FE bank values: " + ", ".join(f"${bank:02X}" for bank in chr_banks) + "\n")
        handle.write(f"maximum dispatches in one trace: {max(row.dispatch_count for row in sequences)}\n\n")
        handle.write("Graphics-writing dispatches by $C890 family:\n")
        for family in sorted(families):
            handle.write(f"  {family}: {families[family]}\n")
        handle.write("\nMethod:\n")
        handle.write("  Reset/profile RAM + reset OAM -> repeated original $C550 dispatches.\n")
        handle.write("  Every nonzero $A0 immediately invokes original $C890 on persistent OAM.\n")
        handle.write("  Persistent $A9/$69 FE-bank shadows are committed with each OAM state.\n")
        handle.write("  A trace ends before re-executing its first repeated ($94/$95,$93) cursor.\n")
        handle.write("  $92 delays are recorded, not expanded into elapsed display frames.\n")
        handle.write("  Live-combat RAM remains at the deterministic reset/profile baseline.\n\n")
        if dependent:
            handle.write("Baseline-state-dependent stops:\n")
            for row in dependent:
                handle.write(
                    f"  {row.binding.opponent} frame ${row.binding.frame_code:02X} "
                    f"stream ${row.binding.stream_ptr:04X}: {row.error}\n"
                )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--dispatches-csv", type=Path, default=Path("docs/live_fight_stream_oam_sequences.csv"))
    parser.add_argument("--sequence-summary-csv", type=Path, default=Path("docs/live_fight_stream_oam_sequence_summary.csv"))
    parser.add_argument("--states-csv", type=Path, default=Path("docs/live_fight_stream_oam_states.csv"))
    parser.add_argument("--summary", type=Path, default=Path("docs/live_fight_stream_oam_summary.txt"))
    args = parser.parse_args()

    image = read_ines(args.rom)
    if image.mapper != 9:
        raise SystemExit(f"ERROR: expected mapper 9/MMC2, got mapper {image.mapper}")
    validate_rev_a_signatures(image.prg)
    headers = read_headers(image.prg)
    by_name = {header.opponent: header for header in headers}
    bindings = load_bindings(args.project_root)
    if len(bindings) != 167:
        raise SystemExit(f"ERROR: expected 167 proven bindings, got {len(bindings)}")

    reset = make_memory(image.prg, headers[0])
    registry = OamRegistry(
        bytes(reset[OAM_BASE:OAM_BASE + OAM_SIZE]), reset[0x00A9], reset[0x0069]
    )
    selector_metadata = load_selector_metadata(args.project_root)
    dispatches: list[DispatchRow] = []
    sequences: list[SequenceRow] = []
    for binding in bindings:
        rows, sequence = trace_binding(
            image.prg, by_name[binding.opponent], binding, registry, selector_metadata
        )
        dispatches.extend(rows)
        sequences.append(sequence)

    write_dispatches(dispatches, args.dispatches_csv)
    write_sequences(sequences, args.sequence_summary_csv)
    write_states(registry.states, args.states_csv)
    write_summary(bindings, dispatches, sequences, registry.states, args.summary)

    print(f"proven bindings: {len(bindings)}")
    print(f"complete control cycles: {sum(row.status == 'complete_control_cycle' for row in sequences)}")
    print(f"baseline-dependent stops: {sum(row.status == 'baseline_state_dependent_stop' for row in sequences)}")
    print(f"ordered dispatches: {len(dispatches)}")
    print(f"graphics updates: {sum(row.status == 'graphics_update' for row in dispatches)}")
    print(f"selector-map-validated updates: {sum(row.selector_map_status == 'validated' for row in dispatches)}")
    print(f"validated low FE bank sets: {sum(row.selector_map_status == 'validated' and row.chr_low_fe_action == 'set' for row in dispatches)}")
    print(f"validated low FE bank keeps: {sum(row.selector_map_status == 'validated' and row.chr_low_fe_action == 'keep' for row in dispatches)}")
    print(f"unique OAM states including reset: {len(registry.states)}")
    print(args.dispatches_csv)
    print(args.sequence_summary_csv)
    print(args.states_csv)
    print(args.summary)


if __name__ == "__main__":
    main()
