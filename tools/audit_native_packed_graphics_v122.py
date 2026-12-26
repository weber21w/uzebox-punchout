#!/usr/bin/env python3
"""Bind the packed-map space saving, unchanged pixels and lookup clock cost."""
import hashlib
import json
from pathlib import Path

from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-packed-graphics-verification-v122.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        h = hashlib.sha256(raw).hexdigest()
        assert expected is None or expected == h, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    def report(path):
        value = json.loads(bind(path))
        assert value['passed'], path
        for source, h in value['source_bindings'].items():
            if source not in bindings:
                bind(source, h)
            else:
                assert bindings[source] == h, source
        return value

    previous = report(ROOT / 'build/native-complete-graphics-verification-v121.json')
    assert not previous['ship_eligible'] and previous['allocated_graphics_component_bytes'] == 52120
    binary_hashes = []
    result_hashes = []
    leaf_hashes = []
    clock_ranges = []
    for cc in ('avr', 'gcc16'):
        folder = ROOT / f'build/native-packed-graphics-{cc}-v122'
        value = report(folder / 'validation.json')
        leaves = report(ROOT / f'build/native-packed-leaves-{cc}-v122/validation.json')
        prior = report(ROOT / f'build/native-complete-graphics-{cc}-v121/validation.json')
        assert value['packed_immutable_graphics_maps'] and not value['ship_eligible']
        assert value['allocated_graphics_component_bytes'] == 50328
        assert value['graphics_bytes_saved'] == 1792 and value['packed_map_bytes'] == 7570
        assert value['highest_load_end'] == 60612
        expected_sections = {'.native_solo_map': 4604, '.native_edge_map': 1220, '.native_referee_map': 1746, '.text': 586}
        for section in value['sections']:
            if section['name'] in expected_sections:
                assert section['bytes'] == expected_sections[section['name']]
        assert value['cases'] == prior['cases'] and sum(value['cases'].values()) == 202186
        assert value['result_sha256'] == prior['result_sha256'] == previous['result_sha256']
        assert value['row_clocks'] == 77 and value['maximum_draw_stack_bytes'] == 4
        assert value['image_cases'] == prior['image_cases']
        assert value['release_sha256'] == previous['release_sha256']
        assert leaves['cases'] == 14302 and leaves['drawing_sections_byte_and_address_exact'] == 6
        assert leaves['results_rejections_and_caller_ABI_exact']
        assert leaves['static_SRAM_added'] == leaves['SPI_bytes_added'] == 0
        ranges = leaves['clock_ranges']
        assert ranges['Mac_boundary']['old_max'] == 63 and ranges['Mac_boundary']['new_max'] == 79
        assert ranges['Mac_boundary']['delta_max'] == 16
        assert ranges['edge_valid']['delta_max'] == 8 and ranges['referee_valid']['delta_max'] == 9
        binary_hashes.append([hashlib.sha256(bind(folder / name)).hexdigest() for name in (
            'graphics.bin', 'relocations.json', 'PackedSoloMap.s', 'PackedEdgeMap.s', 'PackedRefereeMap.s',
            *[f'fight-{match:02}.bin' for match in range(14)])])
        result_hashes.append(value['result_sha256'])
        leaf_hashes.append(leaves['result_sha256'])
        clock_ranges.append(ranges)
    assert binary_hashes[0] == binary_hashes[1]
    assert len(set(result_hashes)) == len(set(leaf_hashes)) == 1
    assert clock_ranges[0] == clock_ranges[1]
    rejected = []
    for steps, directory, expected_bytes in ((12, 'native-joint-mac-avr-v122', 32154),
                                             (60, 'native-joint-mac-60-avr-v122', 30856)):
        folder = ROOT / 'build' / directory
        assert not json.loads(bind(folder / 'validation.json'))['passed']
        for name in ('joint-font.s', 'joint-font.elf'):
            bind(folder / name)
        assert len(bind(folder / 'joint-font.bin')) == expected_bytes
        program, symbols = load(folder / 'joint-font.elf')
        entry_pcs = [pc // 2 for name, pc in symbols.items() if name.startswith('po_joint_row_')]
        assert len(entry_pcs) == 1553 and max(entry_pcs) >= 16384
        assert expected_bytes > 29788
        rejected.append(dict(steps=steps, bytes=expected_bytes, prior_equivalent_bytes=29788,
                             some_A_PCs_outside_16384_word_range=True, pixel_ABI_tests_executed=False,
                             selected=False))
    for path in (Path(__file__), ROOT / 'tools/generate_native_packed_graphics_v122.py',
                 ROOT / 'tools/build_native_packed_graphics_v122.py', ROOT / 'tools/build_native_joint_mac_v122.py',
                 ROOT / 'tools/test_native_packed_graphics_leaves_v122.py', ROOT / 'docs/native_packed_graphics_v122.md'):
        bind(path)
    for path, h in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    result = dict(passed=True, audit_only=True, component_only=True, goal_complete=False,
                  ship_eligible=False, new_release=False, previous_goal_turn='progress',
                  previous_checkpoint='native-complete-graphics-verification-v121.json',
                  allocated_graphics_component_bytes=50328, graphics_bytes_saved=1792,
                  aggregate_other_application_capacity=61440 - 50328, packrom_program_limit=61440,
                  per_compiler_graphics_cases=202186, per_compiler_leaf_cases=14302,
                  per_compiler_total_cases=216488, per_compiler_actual_drawing_cases=58280,
                  row_clocks=77, actual_old_new_pixel_digest_unchanged=True,
                  all_six_drawing_code_sections_byte_and_address_exact=True,
                  compiler_binaries_maps_images_and_test_results_identical=True,
                  SPI_images_byte_identical_to_v121=True, static_SRAM_added=0, SPI_bytes_added=0,
                  packed_lookup_preparation_has_measured_extra_CPU_cost=True,
                  clock_ranges=clock_ranges[0], rejected_joint_compiler_candidates=rejected,
                  actual_full_renderer_game_audio_ISR_integrated=False, complete_application_fit_verified=False,
                  full_preparation_deadline_verified=False, current_field469_and_whole_bout_verified=False,
                  perfect_1_to_1_Mac_mechanics_verified=False, new_original_ROM_execution=False,
                  single_padded_UZE_dependency_requirement_preserved=True,
                  release_sha256=previous['release_sha256'], result_sha256=result_hashes[0],
                  leaf_result_sha256=leaf_hashes[0], source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS packed current fight graphics:', len(bindings), 'bindings;1792B saved;',
          '216488 checks/compiler;77-clock drawing; lookup CPU tradeoff measured; goal INCOMPLETE', flush=True)


if __name__ == '__main__':
    main()
