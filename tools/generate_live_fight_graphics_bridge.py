#!/usr/bin/env python3
"""Generate the compact live-fight graphics lookup used by the C runtime.

The first-dispatch manifest retains the proven frame/no-write distinction and
the raw $C550 state bytes.  The complete selector manifests describe every
renderer-valid $C890 pose selector plus explicit invalid table holes.  Shared
profile maps are emitted once and selected through a compact profile alias.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

FAMILY_IDS = {
    "family0_full": 0,
    "family1_relative": 1,
    "family2_relative": 2,
}
FAMILY_BASES = {0: 0x00, 1: 0x80, 2: 0xC0}
PROVEN_MASK_BYTES = 9  # frame codes $00-$47; current maximum is $41
CHR_LOW_FE_KEEP = 0xFF


@dataclass(frozen=True)
class Row:
    body_bank: int
    matchup: int
    frame_code: int
    writes_graphics: bool
    a0: int
    a1: int
    b0: int
    b1: int
    pose_ptr: int
    family: int


@dataclass(frozen=True)
class SelectorProfile:
    body_bank: int
    matchup: int
    map_id: int


@dataclass(frozen=True)
class SelectorSlot:
    map_id: int
    family: int
    a1: int
    pose_ptr: int
    valid: bool
    chr_low_fe_bank_action_a0_negative: int


def parse_hex(value: str, field: str) -> int:
    if not value:
        raise ValueError(f"missing {field}")
    return int(value, 16)


def read_rows(path: Path) -> list[Row]:
    rows: list[Row] = []
    keys: set[tuple[int, int, int]] = set()
    with path.open(newline="", encoding="utf-8") as handle:
        for source in csv.DictReader(handle):
            status = source["status"]
            if status not in ("ok", "no_graphics_write_on_first_dispatch"):
                raise ValueError(
                    f"unsupported extraction status {status!r} for "
                    f"{source['opponent']} frame {source['frame_code']}"
                )
            body_bank = parse_hex(source["body_bank"], "body_bank")
            matchup = parse_hex(source["matchup"], "matchup")
            frame_code = parse_hex(source["frame_code"], "frame_code")
            if frame_code >= PROVEN_MASK_BYTES * 8:
                raise ValueError(f"frame code 0x{frame_code:02X} exceeds proven-mask range")
            key = (body_bank, matchup, frame_code)
            if key in keys:
                raise ValueError(
                    f"duplicate binding bank=0x{body_bank:02X} "
                    f"matchup=0x{matchup:02X} frame=0x{frame_code:02X}"
                )
            keys.add(key)
            writes = status == "ok"
            family_name = source["c890_family"]
            if writes and family_name not in FAMILY_IDS:
                raise ValueError(f"unsupported C890 family {family_name!r}")
            rows.append(
                Row(
                    body_bank=body_bank,
                    matchup=matchup,
                    frame_code=frame_code,
                    writes_graphics=writes,
                    a0=parse_hex(source["a0"], "a0"),
                    a1=parse_hex(source["a1"], "a1"),
                    b0=parse_hex(source["b0"], "b0"),
                    b1=parse_hex(source["b1"], "b1"),
                    pose_ptr=parse_hex(source["pose_record_ptr"], "pose_record_ptr") if writes else 0,
                    family=FAMILY_IDS[family_name] if writes else 0,
                )
            )
    return sorted(rows, key=lambda row: (row.body_bank, row.matchup, row.frame_code))


def read_selector_profiles(path: Path) -> list[SelectorProfile]:
    profiles: list[SelectorProfile] = []
    keys: set[tuple[int, int]] = set()
    with path.open(newline="", encoding="utf-8") as handle:
        for source in csv.DictReader(handle):
            profile = SelectorProfile(
                body_bank=parse_hex(source["body_bank"], "body_bank"),
                matchup=parse_hex(source["matchup"], "matchup"),
                map_id=int(source["selector_map_id"]),
            )
            key = (profile.body_bank, profile.matchup)
            if key in keys:
                raise ValueError(
                    f"duplicate selector profile bank=0x{profile.body_bank:02X} "
                    f"matchup=0x{profile.matchup:02X}"
                )
            keys.add(key)
            profiles.append(profile)
    return sorted(profiles, key=lambda profile: (profile.body_bank, profile.matchup))


def read_selectors(path: Path) -> list[SelectorSlot]:
    selectors: list[SelectorSlot] = []
    keys: set[tuple[int, int]] = set()
    with path.open(newline="", encoding="utf-8") as handle:
        for source in csv.DictReader(handle):
            status = source["status"]
            if status not in ("ok", "invalid_renderer_record"):
                raise ValueError(f"unsupported selector status {status!r}")
            family_name = source["family"]
            if family_name not in FAMILY_IDS:
                raise ValueError(f"unsupported selector family {family_name!r}")
            family = FAMILY_IDS[family_name]
            if int(source["family_id"]) != family:
                raise ValueError(
                    f"family id mismatch for map {source['selector_map_id']} A1={source['a1']}"
                )
            map_id = int(source["selector_map_id"])
            a1 = parse_hex(source["a1"], "a1")
            if a1 & 1 or not (
                (family == 0 and a1 < 0x80)
                or (family == 1 and 0x80 <= a1 < 0xC0)
                or (family == 2 and a1 >= 0xC0)
            ):
                raise ValueError(f"invalid family/A1 pair map={map_id} family={family} A1=0x{a1:02X}")
            if parse_hex(source["family_offset"], "family_offset") != a1 - FAMILY_BASES[family]:
                raise ValueError(f"invalid family offset map={map_id} A1=0x{a1:02X}")
            key = (map_id, a1)
            if key in keys:
                raise ValueError(f"duplicate selector map={map_id} A1=0x{a1:02X}")
            keys.add(key)
            valid = status == "ok"
            chr_action = source["chr_low_fe_action_a0_negative"]
            chr_bank_text = source["chr_low_fe_bank_a0_negative"]
            if valid and chr_action == "set":
                chr_bank_action = parse_hex(
                    chr_bank_text, "chr_low_fe_bank_a0_negative"
                )
                if chr_bank_action > 0x1F:
                    raise ValueError(
                        f"CHR bank exceeds MMC2 range map={map_id} A1=0x{a1:02X}"
                    )
            elif valid and chr_action == "keep" and not chr_bank_text:
                chr_bank_action = CHR_LOW_FE_KEEP
            elif not valid and chr_action == "invalid" and not chr_bank_text:
                chr_bank_action = CHR_LOW_FE_KEEP
            else:
                raise ValueError(
                    f"invalid CHR action map={map_id} A1=0x{a1:02X}: "
                    f"action={chr_action!r} bank={chr_bank_text!r}"
                )
            selectors.append(
                SelectorSlot(
                    map_id=map_id,
                    family=family,
                    a1=a1,
                    pose_ptr=parse_hex(source["pose_record_ptr"], "pose_record_ptr"),
                    valid=valid,
                    chr_low_fe_bank_action_a0_negative=chr_bank_action,
                )
            )
    return sorted(selectors, key=lambda selector: (selector.map_id, selector.family, selector.a1))


def validate_inputs(
    rows: list[Row], profiles: list[SelectorProfile], selectors: list[SelectorSlot]
) -> None:
    row_profiles = {(row.body_bank, row.matchup) for row in rows}
    profile_map = {(profile.body_bank, profile.matchup): profile.map_id for profile in profiles}
    if set(profile_map) != row_profiles:
        missing = sorted(row_profiles - set(profile_map))
        extra = sorted(set(profile_map) - row_profiles)
        raise ValueError(f"selector profile mismatch: missing={missing!r} extra={extra!r}")

    profile_map_ids = {profile.map_id for profile in profiles}
    selector_map_ids = {selector.map_id for selector in selectors}
    expected_map_ids = set(range(len(profile_map_ids)))
    if profile_map_ids != expected_map_ids or selector_map_ids != expected_map_ids:
        raise ValueError(
            f"selector map ids must be contiguous and shared by profiles/selectors: "
            f"profiles={sorted(profile_map_ids)} selectors={sorted(selector_map_ids)}"
        )

    slot_by_map_a1 = {(selector.map_id, selector.a1): selector for selector in selectors}
    for map_id in sorted(expected_map_ids):
        for family in range(3):
            group = [
                selector
                for selector in selectors
                if selector.map_id == map_id and selector.family == family
            ]
            expected_a1 = list(
                range(FAMILY_BASES[family], FAMILY_BASES[family] + 2 * len(group), 2)
            )
            actual_a1 = [selector.a1 for selector in group]
            if actual_a1 != expected_a1:
                raise ValueError(
                    f"non-dense selector family map={map_id} family={family}: {actual_a1!r}"
                )
            if len(group) > 0xFF:
                raise ValueError(f"selector family too large map={map_id} family={family}")

    for row in rows:
        if not row.writes_graphics:
            continue
        map_id = profile_map[(row.body_bank, row.matchup)]
        selector = slot_by_map_a1.get((map_id, row.a1))
        if selector is None or not selector.valid:
            raise ValueError(
                f"first-dispatch selector missing map={map_id} A1=0x{row.a1:02X}"
            )
        if selector.family != row.family or selector.pose_ptr != row.pose_ptr:
            raise ValueError(
                f"first-dispatch selector mismatch map={map_id} A1=0x{row.a1:02X}"
            )


def header_text() -> str:
    return """#pragma once

#include <uzebox.h>

#define PO_FIGHT_GFX_RESULT_UNPROVEN  0
#define PO_FIGHT_GFX_RESULT_NO_WRITE  1
#define PO_FIGHT_GFX_RESULT_UPDATED   2
#define PO_FIGHT_GFX_RESULT_UNRESOLVED_SELECTOR 3

#define PO_FIGHT_GFX_FAMILY_FULL      0
#define PO_FIGHT_GFX_FAMILY_RELATIVE  1
#define PO_FIGHT_GFX_FAMILY_OVERLAY   2

#define PO_FIGHT_GFX_CHR_LOW_FE_KEEP  0xFF
#define PO_FIGHT_GFX_CHR_LOW_FE_RESET 0x05

typedef struct
{
\tu8 family;
\tu8 chr_low_fe_bank_action;
\tu8 a0;
\tu8 a1;
\tu8 b0;
\tu8 b1;
\tu16 pose_ptr;
} PO_FightGraphicsBinding;

typedef struct
{
\tu8 valid;
\tu8 last_result;
\tu8 source_frame_code;
\tu8 family;
\tu8 chr_low_fe_bank;
\tu8 a0;
\tu8 a1;
\tu8 b0;
\tu8 b1;
\tu16 pose_ptr;
} PO_FightGraphicsState;

void PO_FightGraphics_Reset(PO_FightGraphicsState *state);
u8 PO_FightGraphics_LookupFirstDispatch(u8 body_bank, u8 matchup, u8 frame_code,
\tPO_FightGraphicsBinding *binding);
u8 PO_FightGraphics_LookupState(u8 body_bank, u8 matchup,
\tu8 a0, u8 a1, u8 b0, u8 b1, PO_FightGraphicsBinding *binding);
u8 PO_FightGraphics_ApplyFirstDispatch(PO_FightGraphicsState *state,
\tu8 body_bank, u8 matchup, u8 frame_code);
u8 PO_FightGraphics_ApplyState(PO_FightGraphicsState *state,
\tu8 body_bank, u8 matchup, u8 source_frame_code,
\tu8 a0, u8 a1, u8 b0, u8 b1);
"""


def c_text(
    rows: list[Row], profiles: list[SelectorProfile], selectors: list[SelectorSlot]
) -> str:
    resolved = [row for row in rows if row.writes_graphics]
    proven_masks: dict[tuple[int, int], bytearray] = {}
    for row in rows:
        mask = proven_masks.setdefault(
            (row.body_bank, row.matchup), bytearray(PROVEN_MASK_BYTES)
        )
        mask[row.frame_code >> 3] |= 1 << (row.frame_code & 7)

    pose_ptrs: list[int] = []
    chr_low_fe_actions: list[int] = []
    map_ranges: list[tuple[list[int], list[int]]] = []
    map_count = len({profile.map_id for profile in profiles})
    for map_id in range(map_count):
        starts: list[int] = []
        counts: list[int] = []
        for family in range(3):
            group = [
                selector
                for selector in selectors
                if selector.map_id == map_id and selector.family == family
            ]
            starts.append(len(pose_ptrs))
            counts.append(len(group))
            # $0000 is renderer-valid for two extracted selectors, so reserve
            # $FFFF (outside every mapped body-bank window) for invalid holes.
            pose_ptrs.extend(selector.pose_ptr if selector.valid else 0xFFFF for selector in group)
            chr_low_fe_actions.extend(
                selector.chr_low_fe_bank_action_a0_negative
                if selector.valid else CHR_LOW_FE_KEEP
                for selector in group
            )
        map_ranges.append((starts, counts))

    lines = [
        '#include <string.h>',
        '#include <avr/pgmspace.h>',
        '#include "PunchOutFightGraphics.h"',
        '',
        'typedef struct',
        '{',
        '\tu8 body_bank;',
        '\tu8 matchup;',
        '\tu8 frame_code;',
        '\tu8 a0;',
        '\tu8 a1;',
        '\tu8 b0;',
        '\tu8 b1;',
        '} PO_FightGraphicsEntry;',
        '',
        'typedef struct',
        '{',
        '\tu16 family_start[3];',
        '\tu8 family_count[3];',
        '} PO_FightGraphicsSelectorMap;',
        '',
        'typedef struct',
        '{',
        '\tu8 body_bank;',
        '\tu8 matchup;',
        '\tu8 selector_map_id;',
        f'\tu8 proven_mask[{PROVEN_MASK_BYTES}];',
        '} PO_FightGraphicsProfile;',
        '',
        f'#define PO_FIGHT_GFX_ENTRY_COUNT {len(resolved)}',
        f'#define PO_FIGHT_GFX_SELECTOR_MAP_COUNT {map_count}',
        f'#define PO_FIGHT_GFX_SELECTOR_SLOT_COUNT {len(pose_ptrs)}',
        f'#define PO_FIGHT_GFX_VALID_SELECTOR_COUNT {sum(selector.valid for selector in selectors)}',
        f'#define PO_FIGHT_GFX_PROFILE_COUNT {len(profiles)}',
        '',
        'static const PO_FightGraphicsEntry g_fight_graphics_entries[PO_FIGHT_GFX_ENTRY_COUNT] PROGMEM =',
        '{',
    ]
    for row in resolved:
        lines.append(
            '\t{ 0x%02X, 0x%02X, 0x%02X, 0x%02X, 0x%02X, 0x%02X, 0x%02X },'
            % (
                row.body_bank,
                row.matchup,
                row.frame_code,
                row.a0,
                row.a1,
                row.b0,
                row.b1,
            )
        )
    lines += [
        '};',
        '',
        'static const u16 g_fight_graphics_pose_ptrs[PO_FIGHT_GFX_SELECTOR_SLOT_COUNT] PROGMEM =',
        '{',
    ]
    for offset in range(0, len(pose_ptrs), 8):
        chunk = pose_ptrs[offset : offset + 8]
        lines.append('\t' + ', '.join(f'0x{pose_ptr:04X}' for pose_ptr in chunk) + ',')
    lines += [
        '};',
        '',
        'static const u8 g_fight_graphics_chr_low_fe_actions[PO_FIGHT_GFX_SELECTOR_SLOT_COUNT] PROGMEM =',
        '{',
    ]
    for offset in range(0, len(chr_low_fe_actions), 16):
        chunk = chr_low_fe_actions[offset : offset + 16]
        lines.append('\t' + ', '.join(f'0x{action:02X}' for action in chunk) + ',')
    lines += [
        '};',
        '',
        'static const PO_FightGraphicsSelectorMap g_fight_graphics_selector_maps[PO_FIGHT_GFX_SELECTOR_MAP_COUNT] PROGMEM =',
        '{',
    ]
    for starts, counts in map_ranges:
        lines.append(
            '\t{ { %s }, { %s } },'
            % (
                ', '.join(str(start) for start in starts),
                ', '.join(str(count) for count in counts),
            )
        )
    lines += [
        '};',
        '',
        'static const PO_FightGraphicsProfile g_fight_graphics_profiles[PO_FIGHT_GFX_PROFILE_COUNT] PROGMEM =',
        '{',
    ]
    for profile in profiles:
        mask = proven_masks[(profile.body_bank, profile.matchup)]
        lines.append(
            '\t{ 0x%02X, 0x%02X, %u, { %s } },'
            % (
                profile.body_bank,
                profile.matchup,
                profile.map_id,
                ', '.join(f'0x{value:02X}' for value in mask),
            )
        )
    lines += [
        '};',
        '',
        'static u8 LookupSelector(u8 body_bank, u8 matchup, u8 a1,',
        '\tPO_FightGraphicsBinding *binding)',
        '{',
        '\tu8 i;',
        '\tu8 map_id;',
        '\tu8 family;',
        '\tu8 selector_index;',
        '\tu8 selector_count;',
        '\tu16 selector_start;',
        '\tu16 pose_ptr;',
        '',
        '\tif((a1 & 1) != 0)',
        '\t{',
        '\t\treturn 0;',
        '\t}',
        '\tfor(i = 0; i < PO_FIGHT_GFX_PROFILE_COUNT; i++)',
        '\t{',
        '\t\tif(pgm_read_byte(&g_fight_graphics_profiles[i].body_bank) == body_bank &&',
        '\t\t\tpgm_read_byte(&g_fight_graphics_profiles[i].matchup) == matchup)',
        '\t\t{',
        '\t\t\tbreak;',
        '\t\t}',
        '\t}',
        '\tif(i == PO_FIGHT_GFX_PROFILE_COUNT)',
        '\t{',
        '\t\treturn 0;',
        '\t}',
        '\tmap_id = pgm_read_byte(&g_fight_graphics_profiles[i].selector_map_id);',
        '\tif(a1 < 0x80)',
        '\t{',
        '\t\tfamily = PO_FIGHT_GFX_FAMILY_FULL;',
        '\t\tselector_index = a1 >> 1;',
        '\t}',
        '\telse if(a1 < 0xC0)',
        '\t{',
        '\t\tfamily = PO_FIGHT_GFX_FAMILY_RELATIVE;',
        '\t\tselector_index = (a1 - 0x80) >> 1;',
        '\t}',
        '\telse',
        '\t{',
        '\t\tfamily = PO_FIGHT_GFX_FAMILY_OVERLAY;',
        '\t\tselector_index = (a1 - 0xC0) >> 1;',
        '\t}',
        '\tselector_count = pgm_read_byte(',
        '\t\t&g_fight_graphics_selector_maps[map_id].family_count[family]);',
        '\tif(selector_index >= selector_count)',
        '\t{',
        '\t\treturn 0;',
        '\t}',
        '\tselector_start = pgm_read_word(',
        '\t\t&g_fight_graphics_selector_maps[map_id].family_start[family]);',
        '\tpose_ptr = pgm_read_word(',
        '\t\t&g_fight_graphics_pose_ptrs[selector_start + selector_index]);',
        '\tif(pose_ptr == 0xFFFF)',
        '\t{',
        '\t\treturn 0;',
        '\t}',
        '\tbinding->family = family;',
        '\tbinding->chr_low_fe_bank_action = pgm_read_byte(',
        '\t\t&g_fight_graphics_chr_low_fe_actions[selector_start + selector_index]);',
        '\tbinding->pose_ptr = pose_ptr;',
        '\treturn 1;',
        '}',
        '',
        'static u8 IsProvenFrame(u8 body_bank, u8 matchup, u8 frame_code)',
        '{',
        '\tu8 i;',
        '',
        f'\tif(frame_code >= {PROVEN_MASK_BYTES * 8})',
        '\t{',
        '\t\treturn 0;',
        '\t}',
        '\tfor(i = 0; i < PO_FIGHT_GFX_PROFILE_COUNT; i++)',
        '\t{',
        '\t\tif(pgm_read_byte(&g_fight_graphics_profiles[i].body_bank) == body_bank &&',
        '\t\t\tpgm_read_byte(&g_fight_graphics_profiles[i].matchup) == matchup)',
        '\t\t{',
        '\t\t\tu8 value;',
        '\t\t\tvalue = pgm_read_byte(&g_fight_graphics_profiles[i].proven_mask[frame_code >> 3]);',
        '\t\t\treturn (value & (u8)(1U << (frame_code & 7))) != 0 ? 1 : 0;',
        '\t\t}',
        '\t}',
        '\treturn 0;',
        '}',
        '',
        'void PO_FightGraphics_Reset(PO_FightGraphicsState *state)',
        '{',
        '\tmemset(state, 0, sizeof(PO_FightGraphicsState));',
        '\tstate->chr_low_fe_bank = PO_FIGHT_GFX_CHR_LOW_FE_RESET;',
        '}',
        '',
        'u8 PO_FightGraphics_LookupState(u8 body_bank, u8 matchup,',
        '\tu8 a0, u8 a1, u8 b0, u8 b1, PO_FightGraphicsBinding *binding)',
        '{',
        '\tmemset(binding, 0, sizeof(PO_FightGraphicsBinding));',
        '\tif(a0 == 0)',
        '\t{',
        '\t\treturn PO_FIGHT_GFX_RESULT_NO_WRITE;',
        '\t}',
        '\tif(LookupSelector(body_bank, matchup, a1, binding) == 0)',
        '\t{',
        '\t\treturn PO_FIGHT_GFX_RESULT_UNRESOLVED_SELECTOR;',
        '\t}',
        '\tbinding->a0 = a0;',
        '\tif((a0 & 0x80) == 0)',
        '\t{',
        '\t\tbinding->chr_low_fe_bank_action = PO_FIGHT_GFX_CHR_LOW_FE_KEEP;',
        '\t}',
        '\tbinding->a1 = a1;',
        '\tbinding->b0 = b0;',
        '\tbinding->b1 = b1;',
        '\treturn PO_FIGHT_GFX_RESULT_UPDATED;',
        '}',
        '',
        'u8 PO_FightGraphics_LookupFirstDispatch(u8 body_bank, u8 matchup, u8 frame_code,',
        '\tPO_FightGraphicsBinding *binding)',
        '{',
        '\tu8 i;',
        '',
        '\tfor(i = 0; i < PO_FIGHT_GFX_ENTRY_COUNT; i++)',
        '\t{',
        '\t\tif(pgm_read_byte(&g_fight_graphics_entries[i].body_bank) == body_bank &&',
        '\t\t\tpgm_read_byte(&g_fight_graphics_entries[i].matchup) == matchup &&',
        '\t\t\tpgm_read_byte(&g_fight_graphics_entries[i].frame_code) == frame_code)',
        '\t\t{',
        '\t\t\tu8 a0;',
        '\t\t\tu8 a1;',
        '\t\t\tu8 b0;',
        '\t\t\tu8 b1;',
        '\t\t\ta0 = pgm_read_byte(&g_fight_graphics_entries[i].a0);',
        '\t\t\ta1 = pgm_read_byte(&g_fight_graphics_entries[i].a1);',
        '\t\t\tb0 = pgm_read_byte(&g_fight_graphics_entries[i].b0);',
        '\t\t\tb1 = pgm_read_byte(&g_fight_graphics_entries[i].b1);',
        '\t\t\treturn PO_FightGraphics_LookupState(body_bank, matchup,',
        '\t\t\t\ta0, a1, b0, b1, binding);',
        '\t\t}',
        '\t}',
        '\tmemset(binding, 0, sizeof(PO_FightGraphicsBinding));',
        '\treturn IsProvenFrame(body_bank, matchup, frame_code) != 0 ?',
        '\t\tPO_FIGHT_GFX_RESULT_NO_WRITE : PO_FIGHT_GFX_RESULT_UNPROVEN;',
        '}',
        '',
        'static void ApplyBinding(PO_FightGraphicsState *state, u8 source_frame_code,',
        '\tconst PO_FightGraphicsBinding *binding)',
        '{',
        '\tstate->valid = 1;',
        '\tstate->source_frame_code = source_frame_code;',
        '\tstate->family = binding->family;',
        '\tif(binding->chr_low_fe_bank_action != PO_FIGHT_GFX_CHR_LOW_FE_KEEP)',
        '\t{',
        '\t\tstate->chr_low_fe_bank = binding->chr_low_fe_bank_action;',
        '\t}',
        '\tstate->a0 = binding->a0;',
        '\tstate->a1 = binding->a1;',
        '\tstate->b0 = binding->b0;',
        '\tstate->b1 = binding->b1;',
        '\tstate->pose_ptr = binding->pose_ptr;',
        '}',
        '',
        'u8 PO_FightGraphics_ApplyFirstDispatch(PO_FightGraphicsState *state,',
        '\tu8 body_bank, u8 matchup, u8 frame_code)',
        '{',
        '\tPO_FightGraphicsBinding binding;',
        '\tu8 result;',
        '',
        '\tresult = PO_FightGraphics_LookupFirstDispatch(body_bank, matchup, frame_code, &binding);',
        '\tstate->last_result = result;',
        '\tif(result == PO_FIGHT_GFX_RESULT_UPDATED)',
        '\t{',
        '\t\tApplyBinding(state, frame_code, &binding);',
        '\t}',
        '\treturn result;',
        '}',
        '',
        'u8 PO_FightGraphics_ApplyState(PO_FightGraphicsState *state,',
        '\tu8 body_bank, u8 matchup, u8 source_frame_code,',
        '\tu8 a0, u8 a1, u8 b0, u8 b1)',
        '{',
        '\tPO_FightGraphicsBinding binding;',
        '\tu8 result;',
        '',
        '\tresult = PO_FightGraphics_LookupState(body_bank, matchup,',
        '\t\ta0, a1, b0, b1, &binding);',
        '\tstate->last_result = result;',
        '\tif(result == PO_FIGHT_GFX_RESULT_UPDATED)',
        '\t{',
        '\t\tApplyBinding(state, source_frame_code, &binding);',
        '\t}',
        '\treturn result;',
        '}',
        '',
    ]
    return '\n'.join(lines)


def write_or_check(path: Path, content: str, check: bool) -> None:
    if check:
        actual = path.read_text(encoding="utf-8") if path.exists() else ""
        if actual != content:
            raise SystemExit(f"ERROR: generated file is stale: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--input", type=Path)
    parser.add_argument("--selector-profiles", type=Path)
    parser.add_argument("--selectors", type=Path)
    parser.add_argument("--header", type=Path)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    root = args.project_root
    input_path = args.input or root / "docs/live_fight_frame_graphics_states.csv"
    profile_path = (
        args.selector_profiles or root / "docs/live_fight_graphics_selector_profiles.csv"
    )
    selector_path = args.selectors or root / "docs/live_fight_graphics_selectors.csv"
    header_path = args.header or root / "src/PunchOutFightGraphics.h"
    source_path = args.source or root / "src/PunchOutFightGraphics.c"
    rows = read_rows(input_path)
    profiles = read_selector_profiles(profile_path)
    selectors = read_selectors(selector_path)
    validate_inputs(rows, profiles, selectors)
    write_or_check(header_path, header_text(), args.check)
    write_or_check(source_path, c_text(rows, profiles, selectors), args.check)

    print(f"proven first-dispatch bindings: {len(rows)}")
    print(f"graphics-writing bindings: {sum(row.writes_graphics for row in rows)}")
    print(f"proven no-write bindings: {sum(not row.writes_graphics for row in rows)}")
    print(f"renderer-valid selectors: {sum(selector.valid for selector in selectors)}")
    print(
        "negative-A0 selectors setting low FE bank: "
        f"{sum(selector.valid and selector.chr_low_fe_bank_action_a0_negative != CHR_LOW_FE_KEEP for selector in selectors)}"
    )
    print(
        "negative-A0 selectors preserving low FE bank: "
        f"{sum(selector.valid and selector.chr_low_fe_bank_action_a0_negative == CHR_LOW_FE_KEEP for selector in selectors)}"
    )
    print(f"selector slots: {len(selectors)}")
    print(f"unique graphics maps: {len({profile.map_id for profile in profiles})}")
    print(f"fight profiles: {len(profiles)}")
    print("generated bridge is current" if args.check else "generated bridge written")


if __name__ == "__main__":
    main()
