#!/usr/bin/env python3
"""Bind the assembly coordinator and equivalence/fault tests; keep goal open."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-motion-verification-v78.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert expected is None or expected == actual, path
        assert bindings.get(str(path), actual) == actual, path
        bindings[str(path)] = actual
        return raw

    def report(path):
        value = json.loads(bind(path))
        assert value['passed'], path
        for name, expected in value['source_bindings'].items():
            bind(name, expected)
        return value

    prior = report(ROOT / 'build/native-motion-verification-v77.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    comparisons = []
    for cc, previous, cost, stack, fuzz_stack, flash, selfcost, maxrow, maxcall in (
        ('avr', 515941, 423000, 174, 244, 42480, 120024, 17952, 50214),
        ('gcc16', 470335, 420195, 191, 261, 43716, 119880, 18224, 48008),
    ):
        rows_path = ROOT / f'build/native-assembly-fight-rows-{cc}-v78'
        faults_path = ROOT / f'build/native-assembly-row-faults-{cc}-v78'
        rows = report(rows_path / 'validation.json')
        faults = report(faults_path / 'validation.json')
        for value in (rows, faults):
            assert value['assembly_row_coordinator'] and value['per_field_ASM_mapper']
            assert value['rows'] == value['accepted_rows'] == 2022 and value['rejected_rows'] == 0
            assert value['host_semantic_bytes_and_rejections_identical']
            assert value['clipped_capture_fixtures'] == 6 and value['invalid_inputs'] == 13
            for key in ('transfer_faults', 'edge_instruction_faults', 'referee_selector_instruction_faults',
                        'right_clip_instruction_faults', 'mapper_instruction_faults'):
                assert value[key] == 2
            assert value['invalid_mapper_cache_cases'] == 6 and value['mapper_Begin_included_in_timing']
            assert value['ABI_and_memory_guards'] and value['unchanged_SPI_image_and_OAM']
            assert value['maximum_component_stack_bytes'] == stack and value['linked_component_text_bytes'] == flash
            assert value['maximum_row_call_clocks'] == maxrow and value['maximum_component_call_clocks'] == maxcall
            assert value['binary_extent_bytes'] == 60942 and value['workspace_bytes'] == 432
            assert value['new_static_SRAM_in_producer'] == value['new_SPI_allocation_bytes'] == 0
            profile = value['Sandman_row_phase_instruction_profile']
            assert sum(profile.values()) == cost and profile['PO_NativeFightRows_AssemblyBuild'] == selfcost
            assert profile['PO_NativeRow_Foreground'] == 86962
            assert value['profiled_Sandman_rows'] == 144
            for case in value['Sandman_mapper_and_rows']:
                assert case['begin_clocks'] == 36620 and case['row_clocks'] == cost
                assert case['clocks'] == cost + 36620 > 124440 and case['SPI_payload_bytes'] == 962
                assert not case['complete_field_prepared']
        assert bind(rows_path / 'rows.bin') == bind(faults_path / 'rows.bin')
        assert faults['coordinator_instruction_boundaries'] == 536
        assert faults['coordinator_epoch_and_close_faults'] == 1072
        assert faults['interrupted_before_final_admission_rejects_atomically']
        assert not faults['frontend_publication_and_nested_IRQ_verified']
        fuzz = report(ROOT / f'build/native-assembly-rows-fuzz-{cc}-v78/validation.json')
        assert fuzz['seed'] == 0x4697801 and fuzz['captured_fields'] == 56 and fuzz['synthetic_OAM_fields'] == 64
        assert fuzz['compared_rows'] == 1603 and fuzz['accepted_rows'] == 1182 and fuzz['rejected_rows'] == 421
        assert fuzz['warm_row_calls'] == 1320 and fuzz['alias_boundary_cases'] == 122
        assert fuzz['actual_C_and_ASM_AVR_and_kernel_SPI'] and fuzz['ABI_and_memory_guards']
        assert fuzz['unchanged_SPI_and_OAM'] and fuzz['failure_output_unchanged']
        assert fuzz['maximum_component_stack_bytes'] == fuzz['maximum_row_stack_bytes'] == fuzz_stack
        reference_stack = 250 if cc == 'avr' else 231
        assert fuzz['maximum_reference_component_stack_bytes'] == fuzz['maximum_reference_row_stack_bytes'] == reference_stack
        assert not fuzz['original_ROM_movement_coverage_added']
        for value in (rows, faults, fuzz):
            assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
            assert not value['field469_verified'] and not value['whole_bout_pacing_verified']
        comparisons.append(dict(compiler=cc, previous_mapper_and_rows_clocks=previous,
            mapper_begin_clocks=36620, row_phase_clocks=cost, total_clocks=cost+36620,
            reduction_including_setup=1-(cost+36620)/previous, selected_row_component_stack=stack,
            fuzz_row_component_stack=fuzz_stack,
            reference_fuzz_stack=fuzz['maximum_reference_row_stack_bytes'],
            component_flash=flash, instruction_profile=rows['Sandman_row_phase_instruction_profile']))
    allocated = report(ROOT / 'build/native-referee-ready-allocated-v75/validation.json')
    assert allocated['minimum_free_bytes'] == 20791 and allocated['cases'][11]['free_bytes'] == 30758
    bind(ROOT / 'dist/128k/PUNCHOUT.UZE', prior['release_sha256'])
    for path in (Path(__file__), ROOT / 'docs/native_assembly_coordinator.md'):
        bind(path)
    for path, expected in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    value = dict(passed=True, all_selected_functional_component_tests_passed=True,
        all_component_tests_passed=False, all_timing_gates_passed=False, goal_complete=False,
        ship_eligible=False, new_release=False, previous_checkpoint='native-motion-verification-v77.json',
        previous_goal_turn='progress', current_goal_turn='progress', release_sha256=prior['release_sha256'],
        capacity=131072, minimum_free_bytes=20791, Sandman_free_bytes=30758,
        row_coordinator_in_assembly=True, coordinator_frame_bytes=63,
        C_ASM_differential_cases_per_compiler=1603, instruction_faults_per_compiler=1072,
        full_native_frontend_integrated=False, all_performance_critical_elements_in_assembly=False,
        full_target_flash_fit_verified=False, full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False, field469_handoff_verified=False,
        whole_bout_pacing_verified=False, whole_game_preparation_deadline_verified=False,
        whole_game_content_and_state_coverage_verified=False, full_ISR_and_upper_screen_verified=False,
        new_original_ROM_movement_proof=False, comparisons=comparisons,
        packaging_requirement=prior['packaging_requirement'], source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('VERIFIED v78:', len(bindings), 'bindings; ASM coordinator/fuzz/fault gates PASS; speed gate FAILS; goal ACTIVE / INCOMPLETE')


if __name__ == '__main__':
    main()
