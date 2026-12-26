#!/usr/bin/env python3
"""Bind immutable mapper proofs, including setup cost and failed ship gates."""
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-motion-verification-v77.json'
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

    subprocess.run(['python3', str(ROOT / 'tools/generate_native_mapper_rows.py'), '--check'], check=True)
    prior = report(ROOT / 'build/native-motion-verification-v76.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    comparisons = []
    for cc, old, rows_cost, stack, flash, maxrow, maxcomponent, setupmax, setupstack, selfcost in (
        ('avr', 852740, 479321, 213, 43622, 18659, 50105, 52198, 44, 299870),
        ('gcc16', 799625, 433715, 196, 43472, 18132, 47978, 49994, 43, 247085),
    ):
        unit = report(ROOT / f'build/native-mapper-batch-{cc}-v77/validation.json')
        assert unit['fields'] == 2127 and not unit['smoke_only']
        assert unit['captured_distinct_fields'] == 143 and unit['fuzz_fields'] == 1024
        assert unit['all_Y_first_eight_fields'] == 960
        assert unit['pattern_address_line_comparisons'] == 510480 and unit['actual_query_comparisons'] == 22190
        assert unit['invalid_cases'] == 21 and unit['background_IRQ_faults'] == 4
        assert unit['maximum_background_calls'] == 31 and unit['same_pointer_epoch_reinitializations'] == 3
        assert unit['begin_calls'] == 2146 and unit['query_calls'] == 22203
        assert unit['workspace_bytes'] == unit['metadata_cache_offset'] == 432
        assert unit['actual_AVR_and_physical_stack'] and unit['ABI_OAM_and_workspace_guards']
        assert unit['maximum_component_stack_bytes'] == 20 and unit['maximum_query_clocks'] == 84
        displays = report(ROOT / f'build/native-mapper-displays-{cc}-v77/validation.json')
        assert displays['displays'] == 425 and displays['original_PPU_latch_comparisons'] == 101575
        assert displays['actual_body_line_queries'] == 61200 and displays['all_captured_referee_displays_included']
        assert displays['actual_kernel_SPI_and_real_shadow'] and displays['query_SPI_reads'] == 0
        assert displays['maximum_begin_clocks'] == setupmax and displays['maximum_component_stack_bytes'] == setupstack
        assert displays['maximum_query_clocks'] == 82 and displays['ABI_OAM_workspace_and_SPI_guards']
        assert max(c['SPI_payload_bytes'] for c in displays['cases']) == 117
        faults = report(ROOT / f'build/native-mapper-begin-faults-{cc}-v77/validation.json')
        assert faults['receive_boundaries'] == 117 and faults['actual_SPI_interruptions'] == 236
        assert faults['all_failed_caches_invalid'] and faults['all_receive_epoch_and_close_boundaries']
        assert faults['epoch_wrap_verified'] and faults['actual_AVR_and_kernel_SPI']
        assert faults['ABI_OAM_SPI_workspace_and_stack_guards'] and faults['AVR_calls'] == 472
        rows = report(ROOT / f'build/native-mapper-fight-rows-{cc}-v77/validation.json')
        assert rows['rows'] == rows['accepted_rows'] == 2022 and rows['rejected_rows'] == 0
        assert rows['clipped_capture_fixtures'] == 6 and rows['invalid_inputs'] == 13
        for key in ('transfer_faults', 'edge_instruction_faults', 'referee_selector_instruction_faults',
                    'right_clip_instruction_faults', 'mapper_instruction_faults'):
            assert rows[key] == 2
        assert rows['invalid_mapper_cache_cases'] == 6 and rows['mapper_Begin_included_in_timing']
        assert rows['ABI_and_memory_guards'] and rows['unchanged_SPI_image_and_OAM']
        assert rows['maximum_component_stack_bytes'] == stack and rows['linked_component_text_bytes'] == flash
        assert rows['maximum_row_call_clocks'] == maxrow and rows['maximum_component_call_clocks'] == maxcomponent
        assert rows['binary_extent_bytes'] == 60942 and rows['workspace_bytes'] == 432
        profile = rows['Sandman_row_phase_instruction_profile']
        assert sum(profile.values()) == rows_cost and profile['PO_NativeFightRows_MemoMapperBuild'] == selfcost
        assert profile['PO_NativeRow_Foreground'] == 86962 and profile['kernel_SPI_address_helpers'] == 5130
        assert profile['PO_NativeMapperBatch_LineHigh'] == 12464 and rows['profiled_Sandman_rows'] == 144
        assert len(rows['Sandman_mapper_and_rows']) == 2
        for case in rows['Sandman_mapper_and_rows']:
            assert case['begin_clocks'] == 36620 and case['row_clocks'] == rows_cost
            assert case['clocks'] == 36620 + rows_cost > 124440 and case['SPI_payload_bytes'] == 962
            assert not case['complete_field_prepared']
        for case in rows['Sandman_single_color_field_attempts']:
            assert case['attempted_rows'] == case['accepted_rows'] == 144 and case['clocks'] == rows_cost
        for value in (unit, displays, faults, rows):
            assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
        for value in (unit, displays, faults):
            assert value['new_static_SRAM_bytes'] == value['new_SPI_bytes'] == 0
        assert rows['new_static_SRAM_in_producer'] == rows['new_SPI_allocation_bytes'] == 0
        comparisons.append(dict(compiler=cc, previous_row_clocks=old, mapper_begin_clocks=36620,
            row_phase_clocks=rows_cost, total_clocks=36620+rows_cost,
            reduction_including_setup=1-(36620+rows_cost)/old, instruction_profile=profile,
            component_stack=stack, component_flash=flash))
    allocated = report(ROOT / 'build/native-referee-ready-allocated-v75/validation.json')
    assert allocated['minimum_free_bytes'] == 20791 and allocated['cases'][11]['free_bytes'] == 30758
    bind(ROOT / 'dist/128k/PUNCHOUT.UZE', prior['release_sha256'])
    for path in (Path(__file__), ROOT / 'docs/native_mapper_batch.md'):
        bind(path)
    for path, expected in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    result = dict(passed=True, all_selected_functional_component_tests_passed=True,
        all_component_tests_passed=False, all_timing_gates_passed=False, goal_complete=False,
        ship_eligible=False, new_release=False, previous_checkpoint='native-motion-verification-v76.json',
        previous_goal_turn='progress', current_goal_turn='progress', release_sha256=prior['release_sha256'],
        capacity=131072, minimum_free_bytes=20791, Sandman_free_bytes=30758,
        immutable_per_display_ASM_mapper_implemented=True, fuzzy_mapper_fields_per_compiler=2127,
        original_PPU_latch_comparisons_per_compiler=101575, actual_SPI_setup_faults_per_compiler=236,
        full_native_frontend_integrated=False, all_performance_critical_elements_in_assembly=False,
        full_target_flash_fit_verified=False, full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False, field469_handoff_verified=False,
        whole_bout_pacing_verified=False, whole_game_preparation_deadline_verified=False,
        whole_game_content_and_state_coverage_verified=False, full_ISR_and_upper_screen_verified=False,
        comparisons=comparisons, packaging_requirement=prior['packaging_requirement'], source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('VERIFIED v77:', len(bindings), 'bindings; mapper/row component gates PASS; speed gate FAILS; goal ACTIVE / INCOMPLETE')


if __name__ == '__main__':
    main()
