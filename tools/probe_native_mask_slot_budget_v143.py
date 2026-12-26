#!/usr/bin/env python3
"""Measure cache slots against actual live regions of all existing128K images."""
import hashlib
import json
from pathlib import Path

from native_port_palette import profile
from test_native_mac_composite_rows import REGS

ROOT = Path(__file__).resolve().parents[1]
CAPACITY = 131072


def main():
    output = ROOT / 'build/native-mask-slot-budget-v143.json'
    output.write_text('{"passed":false,"ship_eligible":false}\n');bindings = {}

    def bind(path):
        path = Path(path).resolve();raw = path.read_bytes();bindings[str(path)] = hashlib.sha256(raw).hexdigest()
        return raw

    cases = [];palette_cases = []
    cartridge = bind(ROOT / 'default/PUNCHOUT.UZE');bind(ROOT / 'assets/punchout.nes')
    assert set(REGS) == {0, 114, 255, 183, 23}
    mac_roles = {(0, 134), (114, 114), (255, 255), (183, 183), (23, 23)}
    for match in range(14):
        folder = ROOT / 'build/native-packed-graphics-gcc16-v122'
        layout = json.loads(bind(folder / f'fight-{match:02}.json'));image = bind(folder / f'fight-{match:02}.bin')
        assert len(image) == layout['capacity'] == CAPACITY
        assert hashlib.sha256(image).hexdigest() == layout['sha256']
        occupied = bytearray(CAPACITY)
        for r in layout['regions']:
            a, n = r['address'], r['bytes'];assert 0 <= a <= a + n <= CAPACITY
            assert not any(occupied[a:a + n]), (match, r['name'])
            occupied[a:a + n] = bytes([1]) * n
        assert sum(occupied) == layout['used_bytes']
        assert CAPACITY - sum(occupied) == layout['free_bytes']
        holes = [];start = None
        for at, used in enumerate((*occupied, 1)):
            if not used and start is None:start = at
            if used and start is not None:holes.append(dict(address=start, bytes=at - start));start = None
        budgets = []
        for rows in (144, 224):
            for stride in (64, 128):
                # Conservatively reserve the lookahead read beyond the final
                # compact slot rather than borrowing an adjacent live asset.
                guard = max(0, 76 - stride)
                field = (rows + 1) * stride + guard
                available_extents = sum(h['bytes'] // field for h in holes)
                budgets.append(dict(rows=rows, stride=stride, terminal_slots=1,
                                    field_slot_bytes=(rows + 1) * stride, read_guard_bytes=guard,
                                    two_fields_bytes=2 * field,
                                    total_free_space_sufficient=layout['free_bytes'] >= 2 * field,
                                    current_holes_hold_two_contiguous_fields=available_extents >= 2,
                                    additional_bytes_needed_if_other_regions_unchanged=max(0, 2 * field - layout['free_bytes'])))
        cases.append(dict(match=match, protected_live_region_bytes=sum(occupied), free_bytes=layout['free_bytes'],
                          largest_free_extent=max(h['bytes'] for h in holes), budgets=budgets))
        fixed = profile(match);assert fixed['cartridge_sha256'] == hashlib.sha256(cartridge).hexdigest()
        historical = json.loads(bind(ROOT / f'build/native-palette-hash-v48/palette-{match:02}.json'))
        union = mac_roles | {(v, v) for v in fixed['port_palette']}
        prior = {tuple(c) for c in historical['colors']}
        palette_cases.append(dict(match=match, fixed_opponent_plus_Mac_roles=len(union),
                                  semantic_color_pairs=[list(c) for c in sorted(union)],
                                  historical_palette_color_pairs=len(prior),
                                  fixed_roles_missing_from_historical_palette=[list(c) for c in sorted(union - prior)],
                                  includes_full_referee_HUD_crowd_or_scene_palette=False))
    for name in ('native_port_palette.py', 'test_native_mac_composite_rows.py', 'test_native_solo_mac_pixels.py',
                 'fight_sprite_palette.py', 'probe_128k_handoff_prep.py', 'probe_128k_round_buffers.py', 'extract_chr_graphics.py'):
        bind(ROOT / 'tools' / name)
    bind(Path(__file__))
    for name, h in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == h, name
    result = dict(passed=True, allocation_probe_only=True, all14_existing_images_unchanged=True,
                  existing_live_regions_preserved=True, existing_assets_or_graphics_retired=False,
                  compact224_two_field_slot_bytes=28800, compact224_two_field_guarded_bytes=28824,
                  compact144_two_field_slot_bytes=18560, compact144_two_field_guarded_bytes=18584,
                  old224_two_field_slot_bytes=57600, code_and_metadata_extra_space_not_included=True,
                  compact_slots_are_not_complete_game_fit=True, new_runtime_layout_allocated=False,
                  fixed_role_palette_inventory=palette_cases, full_current_scene_palette_coverage=False,
                  full_application_fit_verified=False, ship_eligible=False, goal_complete=False,
                  cases=cases, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    fits = sum(next(b for b in c['budgets'] if b['rows'] == 224 and b['stride'] == 64)['current_holes_hold_two_contiguous_fields'] for c in cases)
    print('PASS current-image slot budget:14 images; compact224 double-cache fits current holes in', fits, 'images', flush=True)


if __name__ == '__main__':main()
