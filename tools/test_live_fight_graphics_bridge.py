#!/usr/bin/env python3
"""Validate generated live-fight graphics data and its C lookup semantics."""
from __future__ import annotations

import argparse
import csv
import shutil
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

from generate_live_fight_graphics_bridge import FAMILY_IDS


def hx(value: str) -> int:
    return int(value, 16)


def harness_text(
    rows: list[dict[str, str]],
    profiles: list[dict[str, str]],
    selectors: list[dict[str, str]],
) -> tuple[str, int, int]:
    checks: list[str] = []
    selector_checks: list[str] = []
    edge_checks: list[str] = []
    first_update: dict[str, str] | None = None
    first_no_write: dict[str, str] | None = None
    code = 1000

    selectors_by_map: dict[int, list[dict[str, str]]] = defaultdict(list)
    for selector in selectors:
        selectors_by_map[int(selector["selector_map_id"])].append(selector)
    profile_map = {
        (hx(profile["body_bank"]), hx(profile["matchup"])):
            int(profile["selector_map_id"])
        for profile in profiles
    }
    selector_map = {
        (map_id, hx(selector["a1"])): selector
        for map_id, map_selectors in selectors_by_map.items()
        for selector in map_selectors
    }

    def chr_action_expression(selector: dict[str, str], a0: int = 0x80) -> str:
        if (a0 & 0x80) == 0:
            return "PO_FIGHT_GFX_CHR_LOW_FE_KEEP"
        if selector["chr_low_fe_action_a0_negative"] == "keep":
            return "PO_FIGHT_GFX_CHR_LOW_FE_KEEP"
        if selector["chr_low_fe_action_a0_negative"] == "set":
            return f"0x{hx(selector['chr_low_fe_bank_a0_negative']):02X}"
        raise ValueError(f"invalid selector CHR action: {selector!r}")

    def add_check(lines: list[str], expression: str) -> None:
        nonlocal code
        lines.append(f"\tCHECK({expression}, {code});")
        code += 1

    for row in rows:
        body = hx(row["body_bank"])
        matchup = hx(row["matchup"])
        frame = hx(row["frame_code"])
        checks.append(
            f"\tresult = PO_FightGraphics_LookupFirstDispatch(0x{body:02X}, "
            f"0x{matchup:02X}, 0x{frame:02X}, &binding);"
        )
        if row["status"] == "ok":
            first_update = first_update or row
            selector = selector_map[
                (profile_map[(body, matchup)], hx(row["a1"]))
            ]
            add_check(checks, "result == PO_FIGHT_GFX_RESULT_UPDATED")
            add_check(checks, f"binding.family == {FAMILY_IDS[row['c890_family']]}")
            add_check(
                checks,
                "binding.chr_low_fe_bank_action == "
                f"{chr_action_expression(selector, hx(row['a0']))}",
            )
            add_check(
                checks,
                f"binding.a0 == 0x{hx(row['a0']):02X} && "
                f"binding.a1 == 0x{hx(row['a1']):02X}",
            )
            add_check(
                checks,
                f"binding.b0 == 0x{hx(row['b0']):02X} && "
                f"binding.b1 == 0x{hx(row['b1']):02X}",
            )
            add_check(checks, f"binding.pose_ptr == 0x{hx(row['pose_record_ptr']):04X}")
        else:
            first_no_write = first_no_write or row
            add_check(checks, "result == PO_FIGHT_GFX_RESULT_NO_WRITE")

    expanded_valid = 0
    expanded_invalid = 0
    for profile in profiles:
        body = hx(profile["body_bank"])
        matchup = hx(profile["matchup"])
        map_id = int(profile["selector_map_id"])
        candidate_a1: set[int] = set()
        for selector in selectors_by_map[map_id]:
            a1 = hx(selector["a1"])
            candidate_a1.add(a1)
            family = FAMILY_IDS[selector["family"]]
            selector_checks.append(
                f"\tresult = PO_FightGraphics_LookupState(0x{body:02X}, "
                f"0x{matchup:02X}, 0xA5, 0x{a1:02X}, 0x3C, 0xC3, &binding);"
            )
            if selector["status"] == "ok":
                expanded_valid += 1
                add_check(selector_checks, "result == PO_FIGHT_GFX_RESULT_UPDATED")
                add_check(
                    selector_checks,
                    f"binding.family == {family} && "
                    f"binding.pose_ptr == 0x{hx(selector['pose_record_ptr']):04X}",
                )
                add_check(
                    selector_checks,
                    "binding.chr_low_fe_bank_action == "
                    f"{chr_action_expression(selector)}",
                )
                add_check(
                    selector_checks,
                    f"binding.a0 == 0xA5 && binding.a1 == 0x{a1:02X} && "
                    "binding.b0 == 0x3C && binding.b1 == 0xC3",
                )
            else:
                expanded_invalid += 1
                add_check(
                    selector_checks,
                    "result == PO_FIGHT_GFX_RESULT_UNRESOLVED_SELECTOR",
                )
                add_check(selector_checks, "binding.pose_ptr == 0")

        missing_even = next(value for value in range(0, 256, 2) if value not in candidate_a1)
        edge_checks.append(
            f"\tresult = PO_FightGraphics_LookupState(0x{body:02X}, "
            f"0x{matchup:02X}, 0x80, 0x{missing_even:02X}, 0x00, 0x00, &binding);"
        )
        add_check(edge_checks, "result == PO_FIGHT_GFX_RESULT_UNRESOLVED_SELECTOR")
        edge_checks.append(
            f"\tresult = PO_FightGraphics_LookupState(0x{body:02X}, "
            f"0x{matchup:02X}, 0x80, 0x01, 0x00, 0x00, &binding);"
        )
        add_check(edge_checks, "result == PO_FIGHT_GFX_RESULT_UNRESOLVED_SELECTOR")

    if first_update is None or first_no_write is None:
        raise ValueError("manifest must contain update and no-write rows")
    u = first_update
    n = first_no_write
    update_profile = (hx(u["body_bank"]), hx(u["matchup"]))
    update_map_id = profile_map[update_profile]
    candidate_a1 = {hx(selector["a1"]) for selector in selectors_by_map[update_map_id]}
    unknown_a1 = next(value for value in range(0, 256, 2) if value not in candidate_a1)
    set_keep_choice: tuple[dict[str, str], dict[str, str], dict[str, str]] | None = None
    for profile in profiles:
        profile_selectors = [
            selector
            for selector in selectors_by_map[int(profile["selector_map_id"])]
            if selector["status"] == "ok"
        ]
        setting = next(
            (
                selector for selector in profile_selectors
                if selector["chr_low_fe_action_a0_negative"] == "set"
                and hx(selector["chr_low_fe_bank_a0_negative"]) != 0x05
            ),
            None,
        )
        keeping = next(
            (
                selector for selector in profile_selectors
                if selector["chr_low_fe_action_a0_negative"] == "keep"
            ),
            None,
        )
        if setting is not None and keeping is not None:
            set_keep_choice = (profile, setting, keeping)
            break
    if set_keep_choice is None:
        raise ValueError("no profile has both a non-reset bank set and keep selector")
    bank_profile, bank_setter, bank_keeper = set_keep_choice
    bank_body = hx(bank_profile["body_bank"])
    bank_matchup = hx(bank_profile["matchup"])
    selected_bank = hx(bank_setter["chr_low_fe_bank_a0_negative"])
    persistence = [
        "\tPO_FightGraphics_Reset(&state);",
        "\tCHECK(state.valid == 0 && state.chr_low_fe_bank == PO_FIGHT_GFX_CHR_LOW_FE_RESET, 50001);",
        f"\tresult = PO_FightGraphics_ApplyState(&state, 0x{bank_body:02X}, 0x{bank_matchup:02X}, 0xEB, 0x01, 0x{hx(bank_setter['a1']):02X}, 0x00, 0x00);",
        "\tCHECK(result == PO_FIGHT_GFX_RESULT_UPDATED && state.chr_low_fe_bank == PO_FIGHT_GFX_CHR_LOW_FE_RESET, 50002);",
        f"\tresult = PO_FightGraphics_ApplyState(&state, 0x{bank_body:02X}, 0x{bank_matchup:02X}, 0xEC, 0x80, 0x{hx(bank_setter['a1']):02X}, 0x00, 0x00);",
        f"\tCHECK(result == PO_FIGHT_GFX_RESULT_UPDATED && state.chr_low_fe_bank == 0x{selected_bank:02X}, 50003);",
        f"\tresult = PO_FightGraphics_ApplyState(&state, 0x{bank_body:02X}, 0x{bank_matchup:02X}, 0xED, 0x80, 0x{hx(bank_keeper['a1']):02X}, 0x00, 0x00);",
        f"\tCHECK(result == PO_FIGHT_GFX_RESULT_UPDATED && state.chr_low_fe_bank == 0x{selected_bank:02X}, 50004);",
        f"\tresult = PO_FightGraphics_ApplyFirstDispatch(&state, {hx(u['body_bank'])}, {hx(u['matchup'])}, {hx(u['frame_code'])});",
        "\tCHECK(result == PO_FIGHT_GFX_RESULT_UPDATED && state.valid != 0, 50005);",
        "\tsaved_pose = state.pose_ptr;",
        "\tsaved_bank = state.chr_low_fe_bank;",
        f"\tresult = PO_FightGraphics_ApplyFirstDispatch(&state, {hx(n['body_bank'])}, {hx(n['matchup'])}, {hx(n['frame_code'])});",
        "\tCHECK(result == PO_FIGHT_GFX_RESULT_NO_WRITE, 50006);",
        "\tCHECK(state.pose_ptr == saved_pose && state.chr_low_fe_bank == saved_bank && state.valid != 0, 50007);",
        "\tresult = PO_FightGraphics_ApplyFirstDispatch(&state, 0xFF, 0xFF, 0xFF);",
        "\tCHECK(result == PO_FIGHT_GFX_RESULT_UNPROVEN, 50008);",
        "\tCHECK(state.pose_ptr == saved_pose && state.chr_low_fe_bank == saved_bank && state.valid != 0, 50009);",
        f"\tresult = PO_FightGraphics_ApplyState(&state, 0x{update_profile[0]:02X}, 0x{update_profile[1]:02X}, 0xEE, 0x01, 0x{hx(u['a1']):02X}, 0x12, 0x34);",
        "\tCHECK(result == PO_FIGHT_GFX_RESULT_UPDATED, 50010);",
        f"\tCHECK(state.source_frame_code == 0xEE && state.family == {FAMILY_IDS[u['c890_family']]} && state.pose_ptr == 0x{hx(u['pose_record_ptr']):04X}, 50011);",
        f"\tCHECK(state.a0 == 0x01 && state.a1 == 0x{hx(u['a1']):02X} && state.b0 == 0x12 && state.b1 == 0x34, 50012);",
        "\tsaved_state = state;",
        f"\tresult = PO_FightGraphics_ApplyState(&state, 0x{update_profile[0]:02X}, 0x{update_profile[1]:02X}, 0xEF, 0x80, 0x{unknown_a1:02X}, 0x56, 0x78);",
        "\tCHECK(result == PO_FIGHT_GFX_RESULT_UNRESOLVED_SELECTOR, 50013);",
        "\tCHECK(state.valid == saved_state.valid && state.source_frame_code == saved_state.source_frame_code && state.family == saved_state.family && state.chr_low_fe_bank == saved_state.chr_low_fe_bank && state.pose_ptr == saved_state.pose_ptr, 50014);",
        "\tCHECK(state.a0 == saved_state.a0 && state.a1 == saved_state.a1 && state.b0 == saved_state.b0 && state.b1 == saved_state.b1, 50015);",
        f"\tresult = PO_FightGraphics_ApplyState(&state, 0x{update_profile[0]:02X}, 0x{update_profile[1]:02X}, 0xF0, 0x00, 0x{unknown_a1:02X}, 0x9A, 0xBC);",
        "\tCHECK(result == PO_FIGHT_GFX_RESULT_NO_WRITE, 50016);",
        "\tCHECK(state.valid == saved_state.valid && state.source_frame_code == saved_state.source_frame_code && state.family == saved_state.family && state.chr_low_fe_bank == saved_state.chr_low_fe_bank && state.pose_ptr == saved_state.pose_ptr, 50017);",
        "\tCHECK(state.a0 == saved_state.a0 && state.a1 == saved_state.a1 && state.b0 == saved_state.b0 && state.b1 == saved_state.b1, 50018);",
    ]
    source = "\n".join(
        [
            '#include <stdio.h>',
            '#include "PunchOutFightGraphics.h"',
            '#define CHECK(expr, code) do { if(!(expr)) { printf("FAIL %d\\n", (code)); return (code); } } while(0)',
            'int main(void)',
            '{',
            '\tPO_FightGraphicsBinding binding;',
            '\tPO_FightGraphicsState state;',
            '\tPO_FightGraphicsState saved_state;',
            '\tu16 saved_pose;',
            '\tu8 saved_bank;',
            '\tu8 result;',
            *checks,
            *selector_checks,
            *edge_checks,
            '\tresult = PO_FightGraphics_LookupFirstDispatch(0xFF, 0xFF, 0xFF, &binding);',
            '\tCHECK(result == PO_FIGHT_GFX_RESULT_UNPROVEN, 51001);',
            '\tresult = PO_FightGraphics_LookupState(0xFF, 0xFF, 0x80, 0x00, 0x00, 0x00, &binding);',
            '\tCHECK(result == PO_FIGHT_GFX_RESULT_UNRESOLVED_SELECTOR, 51002);',
            *persistence,
            '\tputs("PASS live-fight graphics bridge");',
            '\treturn 0;',
            '}',
            '',
        ]
    )
    return source, expanded_valid, expanded_invalid


def write_stubs(include_dir: Path) -> None:
    avr = include_dir / "avr"
    avr.mkdir(parents=True)
    (include_dir / "uzebox.h").write_text(
        """#pragma once
#include <stdint.h>
typedef uint8_t u8;
typedef uint16_t u16;
#define BTN_A 1
#define BTN_B 2
#define BTN_SELECT 4
#define BTN_START 8
#define BTN_UP 16
#define BTN_DOWN 32
#define BTN_LEFT 64
#define BTN_RIGHT 128
u16 ReadJoypad(u8 index);
void WaitVsync(u8 count);
void ClearVram(void);
void Print(u8 x, u8 y, const char *text);
""",
        encoding="utf-8",
    )
    (avr / "pgmspace.h").write_text(
        """#pragma once
#include <stdint.h>
#include <string.h>
#define PROGMEM
#define PSTR(s) (s)
#define pgm_read_byte(address) (*(const uint8_t *)(address))
#define pgm_read_word(address) (*(const uint16_t *)(address))
#define memcpy_P(destination, source, count) memcpy((destination), (source), (count))
""",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--cc", default="gcc")
    args = parser.parse_args()
    root = args.project_root.resolve()
    cc = shutil.which(args.cc)
    if cc is None:
        raise SystemExit(f"ERROR: C compiler not found: {args.cc}")

    subprocess.run(
        [
            "python3",
            str(root / "tools/generate_live_fight_graphics_bridge.py"),
            "--project-root",
            str(root),
            "--check",
        ],
        check=True,
    )
    with (root / "docs/live_fight_frame_graphics_states.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        rows = list(csv.DictReader(handle))
    with (root / "docs/live_fight_graphics_selector_profiles.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        profiles = list(csv.DictReader(handle))
    with (root / "docs/live_fight_graphics_selectors.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        selectors = list(csv.DictReader(handle))

    harness_source, expanded_valid, expanded_invalid = harness_text(
        rows, profiles, selectors
    )
    with tempfile.TemporaryDirectory(prefix="punchout-gfx-test-") as tmp_name:
        tmp = Path(tmp_name)
        include_dir = tmp / "include"
        write_stubs(include_dir)
        harness = tmp / "bridge_test.c"
        harness.write_text(harness_source, encoding="utf-8")
        exe = tmp / "bridge_test"
        common = [
            cc,
            "-std=c99",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-I",
            str(include_dir),
            "-I",
            str(root / "src"),
        ]
        subprocess.run(
            common
            + [str(root / "src/PunchOutFightGraphics.c"), str(harness), "-o", str(exe)],
            check=True,
        )
        subprocess.run([str(exe)], check=True)

        object_dir = tmp / "objects"
        object_dir.mkdir()
        for source in sorted((root / "src").glob("*.c")):
            subprocess.run(
                common + ["-c", str(source), "-o", str(object_dir / (source.stem + ".o"))],
                check=True,
            )

    valid_count = sum(selector["status"] == "ok" for selector in selectors)
    invalid_count = len(selectors) - valid_count
    set_count = sum(
        selector["status"] == "ok"
        and selector["chr_low_fe_action_a0_negative"] == "set"
        for selector in selectors
    )
    keep_count = sum(
        selector["status"] == "ok"
        and selector["chr_low_fe_action_a0_negative"] == "keep"
        for selector in selectors
    )
    print(f"PASS {len(rows)} proven first-dispatch lookups")
    print(
        f"PASS {valid_count} unique valid selectors across {len(set(s['selector_map_id'] for s in selectors))} maps"
    )
    print(
        f"PASS {expanded_valid} profile-expanded valid and {expanded_invalid} invalid-hole lookups"
    )
    print(f"PASS {invalid_count} explicit invalid selector slots remain unresolved")
    print(f"PASS negative-A0 low FE CHR actions: {set_count} set and {keep_count} keep selectors")
    print("PASS positive nonzero A0 always preserves the low FE CHR bank")
    print("PASS odd/out-of-range/profile-miss selector rejection")
    print("PASS persistent no-write/unproven/unresolved state semantics")
    print("PASS all host C translation units with -Wall -Wextra -Werror")


if __name__ == "__main__":
    main()
