#!/usr/bin/env python3
"""Bind ASM admission equivalence without claiming complete runtime integration."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT/'build/native-motion-verification-v82.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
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
        for source, digest in value['source_bindings'].items():
            bind(source, digest)
        return value

    prior = report(ROOT/'build/native-motion-verification-v81.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    comparisons = []
    kinds = {'all-Mac-match-choices': 22064, 'all-referee-match-choices': 5152,
             'seeded-priority-fuzz': 7168, 'all-length-shapes': 516,
             'origin-boundaries': 96, 'state-boundaries': 12,
             'input-output-alias': 252, 'null-input': 16}
    for cc, old, cost, stack, fuzz_stack, ref_stack, flash, maxrow, maxcall, unit_stack, unit_clocks, ref_clocks in (
        ('avr', 388406, 331077, 140, 214, 250, 42586, 16956, 54043, 116, 22529, 22737),
        ('gcc16', 384759, 332946, 139, 231, 231, 43746, 17146, 51728, 131, 23468, 23279),
    ):
        rows_path = ROOT/f'build/native-admitted-fight-rows-{cc}-v82'
        faults_path = ROOT/f'build/native-admitted-row-faults-{cc}-v82'
        rows = report(rows_path/'validation.json')
        faults = report(faults_path/'validation.json')
        for value in (rows, faults):
            for key in ('assembly_actor_admission', 'assembly_actor_conversion',
                        'field_foreground_groups', 'assembly_actor_decoder',
                        'host_semantic_bytes_and_rejections_identical',
                        'mapper_Begin_included_in_timing', 'ABI_and_memory_guards',
                        'unchanged_SPI_image_and_OAM'):
                assert value[key], key
            assert value['rows'] == value['accepted_rows'] == 2022
            assert value['rejected_rows'] == 0 and value['clipped_capture_fixtures'] == 6
            for key in ('transfer_faults', 'edge_instruction_faults',
                        'referee_selector_instruction_faults', 'right_clip_instruction_faults',
                        'mapper_instruction_faults'):
                assert value[key] == 2, key
            assert value['invalid_inputs'] == 13 and value['invalid_mapper_cache_cases'] == 6
            assert value['maximum_component_stack_bytes'] == stack
            assert value['linked_component_text_bytes'] == flash
            assert value['maximum_row_call_clocks'] == maxrow
            assert value['maximum_component_call_clocks'] == maxcall
            assert value['binary_extent_bytes'] == 60942 and value['workspace_bytes'] == 432
            assert value['new_static_SRAM_in_producer'] == value['new_SPI_allocation_bytes'] == 0
            profile = value['Sandman_row_phase_instruction_profile']
            assert sum(profile.values()) == cost
            assert profile['PO_NativeActor_Find'] == 28188
            assert profile['PO_NativeActor_Row'] == 19233
            assert profile['PO_NativeFieldForeground'] == 43078
            assert profile['PO_NativeActor_Decode'] == 11709
            assert not any('divmod' in name.lower() for name in profile)
            assert value['profiled_Sandman_rows'] == 144
            assert len(value['Sandman_mapper_and_rows']) == 2
            for case in value['Sandman_mapper_and_rows']:
                assert case['begin_clocks'] == 40341 and case['row_clocks'] == cost
                assert case['clocks'] == cost+40341 > 124440
                assert case['SPI_payload_bytes'] == 962 and not case['complete_field_prepared']
        assert bind(rows_path/'rows.bin') == bind(faults_path/'rows.bin')
        for key, expected in {'coordinator_instruction_boundaries': 566,
                              'actor_instruction_boundaries': 181,
                              'foreground_instruction_boundaries': 182,
                              'conversion_instruction_boundaries': 254,
                              'admission_instruction_boundaries': 276,
                              'instruction_boundaries': 1459,
                              'coordinator_epoch_and_close_faults': 2918,
                              'output_program_alias_cases': 5}.items():
            assert faults[key] == expected, key
        assert faults['interrupted_before_final_admission_rejects_atomically']
        assert not faults['frontend_publication_and_nested_IRQ_verified']
        unit = report(ROOT/f'build/native-actor-find-{cc}-v82/validation.json')
        assert unit['seed'] == 0x4698201 and unit['cases'] == 35276
        assert unit['cases_by_kind'] == kinds
        assert unit['virtual_selected'] == 29376 and unit['virtual_Mac'] == 23576
        assert unit['virtual_referee'] == 5800 and unit['physical_fallback_selected'] == 2208
        assert unit['rejected'] == 3692 and unit['input_output_alias_cases'] == 252
        for key in ('actual_C_and_ASM_AVR_and_kernel_SPI', 'independent_priority_geometry_oracle',
                    'ABI_input_output_SPI_and_stack_guards',
                    'failure_output_unchanged_for_disjoint_reader',
                    'mutable_reader_alias_results_match_C'):
            assert unit[key], key
        assert unit['maximum_component_stack_bytes'] == unit['reference_component_stack_bytes'] == unit_stack
        assert unit['maximum_call_clocks'] == unit_clocks
        assert unit['reference_maximum_call_clocks'] == ref_clocks
        assert not unit['original_ROM_movement_coverage_added']
        fuzz = report(ROOT/f'build/native-admitted-rows-fuzz-{cc}-v82/validation.json')
        assert fuzz['seed'] == 0x4697801 and fuzz['captured_fields'] == 56
        assert fuzz['synthetic_OAM_fields'] == 64 and fuzz['compared_rows'] == 1603
        assert fuzz['accepted_rows'] == 1182 and fuzz['rejected_rows'] == 421
        assert fuzz['warm_row_calls'] == 1320 and fuzz['alias_boundary_cases'] == 122
        assert fuzz['maximum_component_stack_bytes'] == fuzz['maximum_row_stack_bytes'] == fuzz_stack
        assert fuzz['maximum_reference_component_stack_bytes'] == fuzz['maximum_reference_row_stack_bytes'] == ref_stack
        for key in ('different_private_cache_formats', 'failed_output_matches_own_pre_call_bytes',
                    'actual_C_and_ASM_AVR_and_kernel_SPI', 'ABI_and_memory_guards',
                    'unchanged_SPI_and_OAM', 'failure_output_unchanged'):
            assert fuzz[key], key
        assert not fuzz['original_ROM_movement_coverage_added']
        for value in (rows, faults, unit, fuzz):
            assert value['component_only'] and not value['runtime_integrated']
            assert not value['ship_eligible'] and not value['field469_verified']
            assert not value['whole_bout_pacing_verified']
        comparisons.append(dict(compiler=cc, previous_mapper_and_rows_clocks=old,
                                mapper_and_groups_begin_clocks=40341,
                                row_phase_clocks=cost, total_clocks=cost+40341,
                                reduction_including_setup=1-(cost+40341)/old,
                                selected_row_component_stack=stack,
                                fuzz_row_component_stack=fuzz_stack,
                                reference_fuzz_stack=ref_stack, component_flash=flash,
                                instruction_profile=rows['Sandman_row_phase_instruction_profile']))
    allocated = report(ROOT/'build/native-referee-ready-allocated-v75/validation.json')
    assert allocated['minimum_free_bytes'] == 20791 and allocated['cases'][11]['free_bytes'] == 30758
    bind(ROOT/'dist/128k/PUNCHOUT.UZE', prior['release_sha256'])
    for path in (Path(__file__), ROOT/'docs/native_actor_admission.md'):
        bind(path)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    value = dict(passed=True, all_selected_functional_component_tests_passed=True,
                 all_component_tests_passed=False, all_timing_gates_passed=False,
                 goal_complete=False, ship_eligible=False, new_release=False,
                 previous_checkpoint='native-motion-verification-v81.json',
                 previous_goal_turn='no progress (source-composition answer)',
                 current_goal_turn='progress', release_sha256=prior['release_sha256'],
                 capacity=131072, minimum_free_bytes=20791, Sandman_free_bytes=30758,
                 actor_admission_in_assembly=True, shared_workspace_bytes=448,
                 direct_admission_cases_per_compiler=35276,
                 whole_row_fuzz_cases_per_compiler=1603,
                 row_instruction_faults_per_compiler=2918,
                 full_native_frontend_integrated=False,
                 all_performance_critical_elements_in_assembly=False,
                 full_target_flash_fit_verified=False, full_target_SRAM_and_stack_verified=False,
                 physical_IRQ_SPI_admission_verified=False, field469_handoff_verified=False,
                 whole_bout_pacing_verified=False, whole_game_preparation_deadline_verified=False,
                 whole_game_content_and_state_coverage_verified=False,
                 full_ISR_and_upper_screen_verified=False, new_original_ROM_movement_proof=False,
                 comparisons=comparisons, packaging_requirement=prior['packaging_requirement'],
                 source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2)+'\n')
    print('VERIFIED v82:', len(bindings), 'bindings; ASM admission/oracle/fuzz/fault gates PASS; speed gate FAILS; goal ACTIVE / INCOMPLETE')


if __name__ == '__main__':
    main()
