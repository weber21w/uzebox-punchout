#!/usr/bin/env python3
"""Bind complete ASM conversion equivalence without claiming a playable target."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v81.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings={}

    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        assert expected is None or actual==expected,path
        assert bindings.get(str(path),actual)==actual,path
        bindings[str(path)]=actual;return raw

    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for path,h in v['source_bindings'].items():bind(path,h)
        return v

    prior=report(ROOT/'build/native-motion-verification-v80.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    comparisons=[]
    expected_kinds={'all-resident-programs':34572,'all-Mac-programs':3152,
        'all-referee-match-programs':10304,'all-referee-right-clips':22490,'all-flags':11520,
        'all-coordinate-bytes':11520,'all-fallback-X':3840,'ID-PC-blank-boundaries':675,
        'seeded-fuzz':8192,'input-output-alias':258,'null-pointer':18}
    for cc,old,cost,stack,fuzz_stack,ref_stack,flash,maxrow,maxcall,unit_ref_stack,unit_ref_clocks in (
        ('avr',394774,348065,140,214,250,42712,17128,54043,14,246),
        ('gcc16',389858,344418,139,231,231,43840,17354,51837,13,233),
    ):
        rows_path=ROOT/f'build/native-placed-fight-rows-{cc}-v81'
        faults_path=ROOT/f'build/native-placed-row-faults-{cc}-v81'
        rows=report(rows_path/'validation.json');faults=report(faults_path/'validation.json')
        for v in (rows,faults):
            assert v['assembly_actor_conversion'] and v['field_foreground_groups'] and v['assembly_actor_decoder']
            assert v['rows']==v['accepted_rows']==2022 and v['rejected_rows']==0
            assert v['host_semantic_bytes_and_rejections_identical'] and v['clipped_capture_fixtures']==6
            for key in ('transfer_faults','edge_instruction_faults','referee_selector_instruction_faults',
                        'right_clip_instruction_faults','mapper_instruction_faults'):assert v[key]==2
            assert v['invalid_inputs']==13 and v['invalid_mapper_cache_cases']==6
            assert v['mapper_Begin_included_in_timing'] and v['ABI_and_memory_guards'] and v['unchanged_SPI_image_and_OAM']
            assert v['maximum_component_stack_bytes']==stack and v['linked_component_text_bytes']==flash
            assert v['maximum_row_call_clocks']==maxrow and v['maximum_component_call_clocks']==maxcall
            assert v['binary_extent_bytes']==60942 and v['workspace_bytes']==432
            assert v['new_static_SRAM_in_producer']==v['new_SPI_allocation_bytes']==0
            profile=v['Sandman_row_phase_instruction_profile']
            assert sum(profile.values())==cost and profile['PO_NativeFightRows_PlacedBuild']==120774
            assert profile['PO_NativeActor_Row']==19233 and profile['PO_NativeFieldForeground']==43078
            assert profile['PO_NativeActor_Decode']==11709 and v['profiled_Sandman_rows']==144
            assert 'PO_NativeReferee_Row' not in profile
            assert len(v['Sandman_mapper_and_rows'])==2
            for case in v['Sandman_mapper_and_rows']:
                assert case['begin_clocks']==40341 and case['row_clocks']==cost
                assert case['clocks']==cost+40341>124440 and case['SPI_payload_bytes']==962
                assert not case['complete_field_prepared']
        assert bind(rows_path/'rows.bin')==bind(faults_path/'rows.bin')
        assert faults['coordinator_instruction_boundaries']==566 and faults['actor_instruction_boundaries']==181
        assert faults['foreground_instruction_boundaries']==182 and faults['conversion_instruction_boundaries']==254
        assert faults['instruction_boundaries']==1183 and faults['coordinator_epoch_and_close_faults']==2366
        assert faults['output_program_alias_cases']==5 and faults['interrupted_before_final_admission_rejects_atomically']
        assert not faults['frontend_publication_and_nested_IRQ_verified']
        unit=report(ROOT/f'build/native-actor-row-{cc}-v81/validation.json')
        assert unit['seed']==0x4698101 and unit['cases']==106541 and unit['accepted']==62588 and unit['rejected']==43953
        assert unit['cases_by_kind']==expected_kinds and unit['all_flag_values']==list(range(256))
        assert unit['resident_rows_enumerated']==34269 and unit['unique_resident_programs']==8643
        assert unit['input_output_alias_cases']==258 and unit['actual_C_and_ASM_AVR'] and unit['independent_coordinate_oracle']
        assert unit['ABI_input_output_and_stack_guards'] and unit['failure_output_unchanged'] and unit['no_SPI_or_static_writes']
        assert unit['maximum_component_stack_bytes']==9 and unit['reference_component_stack_bytes']==unit_ref_stack
        assert unit['maximum_call_clocks']==246 and unit['reference_maximum_call_clocks']==unit_ref_clocks
        assert not unit['original_ROM_movement_coverage_added']
        fuzz=report(ROOT/f'build/native-placed-rows-fuzz-{cc}-v81/validation.json')
        assert fuzz['seed']==0x4697801 and fuzz['captured_fields']==56 and fuzz['synthetic_OAM_fields']==64
        assert fuzz['compared_rows']==1603 and fuzz['accepted_rows']==1182 and fuzz['rejected_rows']==421
        assert fuzz['warm_row_calls']==1320 and fuzz['alias_boundary_cases']==122
        assert fuzz['maximum_component_stack_bytes']==fuzz['maximum_row_stack_bytes']==fuzz_stack
        assert fuzz['maximum_reference_component_stack_bytes']==fuzz['maximum_reference_row_stack_bytes']==ref_stack
        assert fuzz['different_private_cache_formats'] and fuzz['failed_output_matches_own_pre_call_bytes']
        assert fuzz['actual_C_and_ASM_AVR_and_kernel_SPI'] and fuzz['ABI_and_memory_guards']
        assert fuzz['unchanged_SPI_and_OAM'] and fuzz['failure_output_unchanged'] and not fuzz['original_ROM_movement_coverage_added']
        for v in (rows,faults,unit,fuzz):
            assert v['component_only'] and not v['runtime_integrated'] and not v['ship_eligible']
            assert not v['field469_verified'] and not v['whole_bout_pacing_verified']
        comparisons.append(dict(compiler=cc,previous_mapper_and_rows_clocks=old,mapper_and_groups_begin_clocks=40341,
            row_phase_clocks=cost,total_clocks=cost+40341,reduction_including_setup=1-(cost+40341)/old,
            selected_row_component_stack=stack,fuzz_row_component_stack=fuzz_stack,reference_fuzz_stack=ref_stack,
            converter_stack=9,reference_converter_stack=unit_ref_stack,
            converter_maximum_clocks=246,reference_converter_maximum_clocks=unit_ref_clocks,
            component_flash=flash,instruction_profile=rows['Sandman_row_phase_instruction_profile']))
    allocated=report(ROOT/'build/native-referee-ready-allocated-v75/validation.json')
    assert allocated['minimum_free_bytes']==20791 and allocated['cases'][11]['free_bytes']==30758
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_actor_conversion.md'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    value=dict(passed=True,all_selected_functional_component_tests_passed=True,
        all_component_tests_passed=False,all_timing_gates_passed=False,goal_complete=False,
        ship_eligible=False,new_release=False,previous_checkpoint='native-motion-verification-v80.json',
        previous_goal_turn='progress',current_goal_turn='progress',release_sha256=prior['release_sha256'],
        capacity=131072,minimum_free_bytes=20791,Sandman_free_bytes=30758,
        actor_conversion_in_assembly=True,shared_workspace_bytes=448,
        direct_conversion_cases_per_compiler=106541,whole_row_fuzz_cases_per_compiler=1603,
        row_instruction_faults_per_compiler=2366,
        full_native_frontend_integrated=False,all_performance_critical_elements_in_assembly=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False,field469_handoff_verified=False,
        whole_bout_pacing_verified=False,whole_game_preparation_deadline_verified=False,
        whole_game_content_and_state_coverage_verified=False,full_ISR_and_upper_screen_verified=False,
        new_original_ROM_movement_proof=False,comparisons=comparisons,
        packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(value,indent=2)+'\n')
    print('VERIFIED v81:',len(bindings),'bindings; ASM conversion/oracle/fuzz/fault gates PASS; speed gate FAILS; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
