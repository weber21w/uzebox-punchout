#!/usr/bin/env python3
"""Bind complete current fight graphics relocation to the active shipping gates."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-complete-graphics-verification-v121.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert expected is None or actual == expected, path
        assert bindings.get(str(path), actual) == actual, path
        bindings[str(path)] = actual
        return raw

    def report(path):
        value = json.loads(bind(path))
        assert value['passed'], path
        for source, h in value['source_bindings'].items():
            if source in bindings:
                assert bindings[source] == h, source
            else:
                bind(source, h)
        return value

    prior = report(ROOT / 'build/native-shipping-gates-v120.json')
    assert prior['audit_only'] and not prior['ship_eligible'] and prior['packrom_program_limit'] == 61440
    comparisons = []
    hashes = []
    digests = []
    for cc in ('avr', 'gcc16'):
        folder = ROOT / f'build/native-complete-graphics-{cc}-v121'
        graphics = report(folder / 'validation.json')
        assert graphics['component_only'] and not graphics['ship_eligible']
        assert graphics['profiles'] == 14 and graphics['capacity'] == 131072
        assert graphics['legacy_entry_points'] == 1296 and graphics['legacy_font_bytes'] == 24354
        assert graphics['executed_legacy_instructions'] == graphics['legacy_instructions'] == 11502
        assert graphics['indirect_tail_dispatch_sites'] == 71 and graphics['observed_indirect_targets'] == 103
        assert graphics['all_indirect_B_targets_relocated'] and graphics['all_static_legacy_instructions_executed']
        assert graphics['images_and_Mac_map_relocated_together']
        assert graphics['initial_command_buffers_empty_and_reuse_slots_invalid']
        assert graphics['only_metadata_drawing_PC_bytes_changed'] and graphics['no_other_SPI_bytes_changed']
        assert graphics['row_clocks'] == 77 and graphics['maximum_draw_stack_bytes'] == 4
        assert graphics['cases'] == dict(
            physical_old_new_pixel_ABI=6120, actual_relocated_Mac_LPM_lookup=1576,
            Mac_original_model_pixel_ABI=6304, edge_original_model_pixel_ABI=876,
            actual_linked_edge_LPM_lookup=114688, actual_linked_referee_LPM_lookup=5152,
            actual_linked_clipping_bridge_lookup=22490,
            referee_clipped_original_model_pixel_ABI=44980)
        assert sum(graphics['cases'].values()) == 202186
        assert graphics['allocated_graphics_component_bytes'] == 52120 and graphics['highest_load_end'] == 60942
        assert not graphics['complete_application_fit_verified'] and graphics['game_renderer_kernel_audio_not_linked']
        assert graphics['release_sha256'] == prior['release_sha256']
        digests.append(graphics['result_sha256'])
        files = ['graphics.bin', 'relocations.json'] + [f'fight-{m:02}.bin' for m in range(14)]
        hashes.append([hashlib.sha256(bind(folder / name)).hexdigest() for name in files])
        component = report(ROOT / f'build/native-sparse-renderer-{cc}-v119/validation.json')
        comparisons.append(dict(compiler=cc, current_graphics_component_bytes=52120,
                                aggregate_capacity_remaining=61440 - 52120,
                                prior_producer_component_bytes=component['allocated_flash_bytes'],
                                separate_component_plus_complete_legacy_bytes=component['allocated_flash_bytes'] + 24354,
                                sum_is_not_an_infeasibility_lower_bound=True,
                                full_application_fit_verified=False))
    assert hashes[0] == hashes[1] and len(set(digests)) == 1
    for path in (Path(__file__), ROOT / 'docs/native_complete_graphics_v121.md',
                 ROOT / 'tools/build_native_complete_graphics_v121.py'):
        bind(path)
    for path, h in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    result = dict(passed=True, audit_only=True, component_only=True, goal_complete=False,
                  ship_eligible=False, new_release=False, previous_goal_turn='progress',
                  previous_checkpoint='native-shipping-gates-v120.json',
                  profiles=14, capacity=131072, per_compiler_cases=202186,
                  per_compiler_actual_drawing_cases=58280,
                  all_current_physical_and_Mac_edge_referee_draw_dependencies_linked=True,
                  same_pixels_77_clocks_and_draw_ABI_verified=True,
                  source_images_and_release_unchanged=True, compiler_outputs_identical=True,
                  legacy_instruction_bytes=24354, additional_legacy_bytes_beyond_Mac_only=10834,
                  allocated_graphics_component_bytes=52120, comparison=comparisons,
                  all_game_graphics_HUD_crowd_menu_dependencies_inventoried=False,
                  actual_renderer_game_audio_and_ISR_integrated=False,
                  complete_application_fit_verified=False, full_preparation_deadline_verified=False,
                  current_field469_and_whole_bout_verified=False,
                  perfect_1_to_1_Mac_mechanics_verified=False, new_original_ROM_execution=False,
                  single_padded_UZE_with_dependency_payload_requirement_preserved=True,
                  result_sha256=digests[0], release_sha256=prior['release_sha256'], source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS current fight graphics checkpoint:', len(bindings), 'bindings;202186 cases/compiler;',
          '52120 graphics bytes; full game/60KiB fit still incomplete', flush=True)


if __name__ == '__main__':
    main()
