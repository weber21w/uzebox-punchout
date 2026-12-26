#!/usr/bin/env python3
"""Validate committed ordered stream/OAM manifests without requiring the ROM."""
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path


EXPECTED_DISPATCHES = 1412
EXPECTED_UPDATES = 940
EXPECTED_NO_WRITES = 469
EXPECTED_STOPS = 3
EXPECTED_OAM_STATES = 489  # reset plus 488 rendered states
EXPECTED_FAMILIES = {
    "family0_full": 477,
    "family1_relative": 63,
    "family2_relative": 400,
}
EXPECTED_VALIDATED_UPDATES = 939
EXPECTED_CHR_SETS = 435
EXPECTED_CHR_KEEPS = 504
EXPECTED_CHR_BANKS = {0x05, *range(0x08, 0x20)}
EXPECTED_DEPENDENT = {
    ("Mike Tyson", 0x05, 0x40, 0x1B, 0x8DAE),
    ("Piston Honda 1", 0x05, 0x30, 0x1B, 0x8DAE),
    ("Piston Honda 2", 0x05, 0x20, 0x1B, 0x8DAE),
}


def hx(value: str) -> int:
    return int(value, 16)


def key(row: dict[str, str]) -> tuple[str, int, int, int, int]:
    return (
        row["opponent"], hx(row["body_bank"]), hx(row["matchup"]),
        hx(row["frame_code"]), hx(row["stream_ptr"]),
    )


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def visible_sprite_count(oam: bytes) -> int:
    return sum(
        1
        for index in range(3, 64)
        if oam[index * 4] < 0xEF and ((oam[index * 4] + 1) & 0xFF) < 240
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    docs = args.project_root.resolve() / "docs"

    dispatches = read_csv(docs / "live_fight_stream_oam_sequences.csv")
    summaries = read_csv(docs / "live_fight_stream_oam_sequence_summary.csv")
    state_rows = read_csv(docs / "live_fight_stream_oam_states.csv")
    profiles = read_csv(docs / "live_fight_graphics_selector_profiles.csv")
    selectors = read_csv(docs / "live_fight_graphics_selectors.csv")

    assert len(dispatches) == EXPECTED_DISPATCHES
    assert len(summaries) == 167
    assert len(state_rows) == EXPECTED_OAM_STATES
    assert len({key(row) for row in summaries}) == 167

    status_counts = Counter(row["status"] for row in dispatches)
    assert status_counts == Counter({
        "graphics_update": EXPECTED_UPDATES,
        "no_graphics_write": EXPECTED_NO_WRITES,
        "baseline_state_dependent_stop": EXPECTED_STOPS,
    })
    sequence_statuses = Counter(row["status"] for row in summaries)
    assert sequence_statuses == Counter({
        "complete_control_cycle": 164,
        "baseline_state_dependent_stop": 3,
    })
    assert {key(row) for row in summaries if row["status"] != "complete_control_cycle"} == EXPECTED_DEPENDENT
    assert max(int(row["dispatch_count"]) for row in summaries) == 28

    states: list[tuple[bytes, int, int]] = []
    for expected_id, row in enumerate(state_rows):
        assert int(row["oam_state_id"]) == expected_id
        oam = bytes.fromhex(row["oam_hex"])
        chr_low_fe = hx(row["chr_low_fe_raw"])
        chr_high_fe = hx(row["chr_high_fe_raw"])
        assert len(oam) == 256
        assert visible_sprite_count(oam) == int(row["visible_sprites_3_63"])
        assert oam[:12] == bytes.fromhex("5D0020FC00FD200000FE2000")
        assert hx(row["chr_low_fe_bank_mmc2"]) == (chr_low_fe & 0x1F)
        assert hx(row["chr_high_fe_bank_mmc2"]) == (chr_high_fe & 0x1F)
        assert chr_high_fe == 0x1D
        states.append((oam, chr_low_fe, chr_high_fe))
    assert len(set(states)) == EXPECTED_OAM_STATES
    assert states[0] == (
        bytes.fromhex("5D0020FC00FD200000FE2000") + bytes([0xF8]) * 244,
        0x05,
        0x1D,
    )

    profile_maps = {
        (hx(row["body_bank"]), hx(row["matchup"])): int(row["selector_map_id"])
        for row in profiles
    }
    selector_maps = {
        (int(row["selector_map_id"]), hx(row["a1"])): row
        for row in selectors
    }
    groups: dict[tuple[str, int, int, int, int], list[dict[str, str]]] = defaultdict(list)
    for row in dispatches:
        groups[key(row)].append(row)

    family_counts: Counter[str] = Counter()
    validated_updates = 0
    baseline_artifacts = 0
    chr_actions: Counter[str] = Counter()
    validated_chr_banks: set[int] = set()
    summary_by_key = {key(row): row for row in summaries}
    assert set(groups) == set(summary_by_key)
    for sequence_key, rows in groups.items():
        rows.sort(key=lambda row: int(row["dispatch_index"]))
        summary = summary_by_key[sequence_key]
        assert [int(row["dispatch_index"]) for row in rows] == list(range(len(rows)))
        assert len(rows) == int(summary["dispatch_count"])
        assert sum(row["status"] == "graphics_update" for row in rows) == int(summary["graphics_update_count"])
        current_state_id = 0
        sequence_state_ids = {0}
        for index, row in enumerate(rows):
            command_address = (hx(row["command_stream_ptr"]) + hx(row["command_pc_93"])) & 0xFFFF
            assert hx(row["command_address"]) == command_address
            assert 0 <= hx(row["command_byte"]) <= 0xFF
            state_id = int(row["oam_state_id"])
            assert 0 <= state_id < len(states)
            before_low_fe = hx(row["chr_low_fe_before"])
            after_low_fe = hx(row["chr_low_fe_after"])
            high_fe = hx(row["chr_high_fe_after"])
            assert before_low_fe == states[current_state_id][1]
            assert hx(row["chr_low_fe_bank_mmc2"]) == (after_low_fe & 0x1F)
            assert hx(row["chr_high_fe_bank_mmc2"]) == (high_fe & 0x1F)
            assert high_fe == 0x1D

            if row["status"] == "graphics_update":
                assert hx(row["a0"]) != 0
                assert row["c550_instructions"] and row["c890_instructions"]
                changed = sum(
                    a != b for a, b in zip(states[current_state_id][0], states[state_id][0])
                )
                assert changed == int(row["changed_oam_bytes"])
                assert states[state_id][1:] == (after_low_fe, high_fe)
                selector = selector_maps.get(
                    (profile_maps[(sequence_key[1], sequence_key[2])], hx(row["a1"]))
                )
                if row["selector_map_status"] == "validated":
                    assert selector is not None and selector["status"] == "ok"
                    assert row["c890_family"] == selector["family"]
                    assert hx(row["family_table_ptr"]) == hx(selector["family_table_ptr"])
                    assert hx(row["pose_record_ptr"]) == hx(selector["pose_record_ptr"])
                    action = (
                        selector["chr_low_fe_action_a0_negative"]
                        if (hx(row["a0"]) & 0x80) != 0 else "keep"
                    )
                    assert row["chr_low_fe_action"] == action
                    if action == "set":
                        assert after_low_fe & 0x1F == hx(
                            selector["chr_low_fe_bank_a0_negative"]
                        )
                    else:
                        assert action == "keep"
                        assert after_low_fe == before_low_fe
                    chr_actions[action] += 1
                    validated_chr_banks.add(after_low_fe & 0x1F)
                    validated_updates += 1
                else:
                    assert summary["status"] == "baseline_state_dependent_stop"
                    assert row["selector_map_status"] in ("out_of_profile_map", "invalid_profile_slot")
                    assert selector is None or selector["status"] != "ok"
                    assert row["chr_low_fe_action"] == "unvalidated_set"
                    assert before_low_fe == 0x0B
                    assert after_low_fe == 0x0A
                    baseline_artifacts += 1
                current_state_id = state_id
                sequence_state_ids.add(state_id)
                family_counts[row["c890_family"]] += 1
            else:
                assert state_id == current_state_id
                assert int(row["changed_oam_bytes"]) == 0
                assert after_low_fe == before_low_fe
                if row["status"] == "no_graphics_write":
                    assert hx(row["a0"]) == 0
                    assert row["c550_instructions"]
                    assert not row["c890_instructions"]
                    assert not row["error"]
                    assert not row["chr_low_fe_action"]
                else:
                    assert index == len(rows) - 1
                    assert row["error"] == summary["error"]
                    assert row["chr_low_fe_action"] in ("", "invalid_stop")
                assert states[state_id][1:] == (after_low_fe, high_fe)
            assert int(row["visible_sprites_3_63"]) == visible_sprite_count(states[state_id][0])

            if index + 1 < len(rows):
                next_row = rows[index + 1]
                assert hx(row["next_stream_ptr"]) == hx(next_row["command_stream_ptr"])
                assert hx(row["next_pc_93"]) == hx(next_row["command_pc_93"])

        assert len(sequence_state_ids) == int(summary["unique_oam_state_count"])
        if summary["status"] == "complete_control_cycle":
            cycle_start = int(summary["control_cycle_start_dispatch"])
            assert 0 <= cycle_start < len(rows)
            assert hx(summary["repeated_stream_ptr"]) == hx(rows[cycle_start]["command_stream_ptr"])
            assert hx(summary["repeated_pc_93"]) == hx(rows[cycle_start]["command_pc_93"])
            assert hx(rows[-1]["next_stream_ptr"]) == hx(summary["repeated_stream_ptr"])
            assert hx(rows[-1]["next_pc_93"]) == hx(summary["repeated_pc_93"])
            assert not summary["error"]
        else:
            assert not summary["control_cycle_start_dispatch"]
            assert not summary["repeated_stream_ptr"]
            assert not summary["repeated_pc_93"]
            assert summary["error"]

    assert dict(family_counts) == EXPECTED_FAMILIES
    assert validated_updates == EXPECTED_VALIDATED_UPDATES
    assert chr_actions == Counter({"set": EXPECTED_CHR_SETS, "keep": EXPECTED_CHR_KEEPS})
    assert validated_chr_banks == EXPECTED_CHR_BANKS
    assert baseline_artifacts == EXPECTED_UPDATES - EXPECTED_VALIDATED_UPDATES == 1
    referenced_states = {int(row["oam_state_id"]) for row in dispatches}
    assert referenced_states == set(range(EXPECTED_OAM_STATES))

    print("PASS 167 ordered stream traces: 164 cycles and 3 explicit baseline-dependent stops")
    print("PASS 1412 command dispatches and 940 original-renderer OAM updates")
    print("PASS 489 exact OAM/bank states including reset; all byte deltas and visibility counts")
    print("PASS 939 selector-map-validated updates and 1 labeled baseline out-of-map artifact")
    print("PASS persistent low FE bank actions: 435 sets, 504 keeps, 25 selected banks")
    print("PASS command-cursor continuity and repeated-cycle boundaries")


if __name__ == "__main__":
    main()
