#!/usr/bin/env python3
"""Bind exact all61 foreground grouping, including setup and failed ship gates."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v80.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings={}

    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        assert expected is None or actual==expected,path
        assert bindings.get(str(path),actual)==actual,path
        bindings[str(path)]=actual;return raw

    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for path,expected in value['source_bindings'].items():bind(path,expected)
        return value

    for name in ('generate_native_actor_rows.py','generate_native_field_batch.py'):
        subprocess.run(['python3',str(ROOT/'tools'/name),'--check'],check=True)
    prior=report(ROOT/'build/native-motion-verification-v79.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    comparisons=[]
    for cc,old,cost,stack,fuzz_stack,ref_stack,flash,maxrow,maxcall,setupmax,setupstack in (
        ('avr',437517,354433,140,214,250,42718,17144,54043,55836,44),
        ('gcc16',432601,349517,139,231,231,43806,17360,51837,53545,43),
    ):
        unit=report(ROOT/f'build/native-field-batch-{cc}-v80/validation.json')
        assert unit['fields']==2651 and not unit['smoke_only']
        assert unit['captured_distinct_fields']==143 and unit['fuzz_fields']==1024 and unit['all_Y_first_eight_fields']==960
        assert unit['pattern_address_line_comparisons']==636240 and unit['group_mask_comparisons']==47718
        assert unit['foreground_key_comparisons']==15479 and unit['foreground_calls']==15498
        assert unit['foreground_invalid_cases']==19 and unit['invalid_cases']==21 and unit['background_IRQ_faults']==4
        assert unit['same_pointer_epoch_reinitializations']==3 and unit['cache_version_cross_checks']==4
        assert unit['maximum_background_calls']==31 and unit['maximum_component_stack_bytes']==20
        assert unit['actual_AVR_and_physical_stack'] and unit['ABI_OAM_and_workspace_guards']
        assert unit['maximum_foreground_clocks']==3510 and unit['maximum_query_clocks']==84
        assert unit['begin_calls']==2673 and unit['query_calls']==30206 and unit['actual_query_comparisons']==30190
        assert unit['workspace_bytes']==unit['metadata_cache_offset']==432
        rows_path=ROOT/f'build/native-field-fight-rows-{cc}-v80'
        faults_path=ROOT/f'build/native-field-row-faults-{cc}-v80'
        rows=report(rows_path/'validation.json');faults=report(faults_path/'validation.json')
        for value in (rows,faults):
            assert value['field_foreground_groups'] and value['assembly_actor_decoder'] and value['assembly_row_coordinator']
            assert value['rows']==value['accepted_rows']==2022 and value['rejected_rows']==0
            assert value['host_semantic_bytes_and_rejections_identical'] and value['clipped_capture_fixtures']==6
            for key in ('transfer_faults','edge_instruction_faults','referee_selector_instruction_faults',
                        'right_clip_instruction_faults','mapper_instruction_faults'):assert value[key]==2
            assert value['invalid_inputs']==13 and value['invalid_mapper_cache_cases']==6
            assert value['mapper_Begin_included_in_timing'] and value['ABI_and_memory_guards'] and value['unchanged_SPI_image_and_OAM']
            assert value['maximum_component_stack_bytes']==stack and value['linked_component_text_bytes']==flash
            assert value['maximum_row_call_clocks']==maxrow and value['maximum_component_call_clocks']==maxcall
            assert value['binary_extent_bytes']==60942 and value['workspace_bytes']==432
            assert value['new_static_SRAM_in_producer']==value['new_SPI_allocation_bytes']==0
            profile=value['Sandman_row_phase_instruction_profile']
            assert sum(profile.values())==cost and profile['PO_NativeFightRows_FieldBuild']==120918
            assert profile['PO_NativeFieldForeground']==43078 and profile['PO_NativeActor_Decode']==11709
            assert profile['PO_NativeFieldBatch_LineHigh']==12464 and value['profiled_Sandman_rows']==144
            assert len(value['Sandman_mapper_and_rows'])==2
            for case in value['Sandman_mapper_and_rows']:
                assert case['begin_clocks']==40341 and case['row_clocks']==cost
                assert case['clocks']==cost+40341>124440 and case['SPI_payload_bytes']==962
                assert not case['complete_field_prepared']
        assert bind(rows_path/'rows.bin')==bind(faults_path/'rows.bin')
        assert faults['coordinator_instruction_boundaries']==566 and faults['actor_instruction_boundaries']==181
        assert faults['foreground_instruction_boundaries']==182 and faults['instruction_boundaries']==929
        assert faults['coordinator_epoch_and_close_faults']==1858 and faults['output_program_alias_cases']==5
        assert faults['interrupted_before_final_admission_rejects_atomically'] and not faults['frontend_publication_and_nested_IRQ_verified']
        displays=report(ROOT/f'build/native-field-displays-{cc}-v80/validation.json')
        assert displays['displays']==425 and displays['all_captured_referee_displays_included']
        assert displays['original_PPU_latch_comparisons']==101575 and displays['actual_body_line_queries']==61200
        assert displays['foreground_row_comparisons']==61200 and displays['query_SPI_reads']==0
        assert displays['actual_kernel_SPI_and_real_shadow'] and displays['ABI_OAM_workspace_and_SPI_guards']
        assert displays['maximum_foreground_clocks']==987 and displays['maximum_query_clocks']==82
        assert displays['maximum_begin_clocks']==setupmax and displays['maximum_component_stack_bytes']==setupstack
        assert max(case['SPI_payload_bytes'] for case in displays['cases'])==117
        begin=report(ROOT/f'build/native-field-begin-faults-{cc}-v80/validation.json')
        assert begin['receive_boundaries']==117 and begin['actual_SPI_interruptions']==236
        assert begin['group_instruction_boundaries']==67 and begin['actual_group_instruction_interruptions']==134
        assert begin['all_failed_caches_invalid'] and begin['all_receive_epoch_and_close_boundaries'] and begin['epoch_wrap_verified']
        assert begin['actual_AVR_and_kernel_SPI'] and begin['ABI_OAM_SPI_workspace_and_stack_guards']
        assert begin['AVR_calls']==740 and begin['maximum_call_clocks']==setupmax and begin['maximum_component_stack_bytes']==setupstack
        fuzz=report(ROOT/f'build/native-field-rows-fuzz-{cc}-v80/validation.json')
        assert fuzz['seed']==0x4697801 and fuzz['captured_fields']==56 and fuzz['synthetic_OAM_fields']==64
        assert fuzz['compared_rows']==1603 and fuzz['accepted_rows']==1182 and fuzz['rejected_rows']==421
        assert fuzz['warm_row_calls']==1320 and fuzz['alias_boundary_cases']==122
        assert fuzz['maximum_component_stack_bytes']==fuzz['maximum_row_stack_bytes']==fuzz_stack
        assert fuzz['maximum_reference_component_stack_bytes']==fuzz['maximum_reference_row_stack_bytes']==ref_stack
        assert fuzz['different_private_cache_formats'] and fuzz['failed_output_matches_own_pre_call_bytes']
        assert fuzz['actual_C_and_ASM_AVR_and_kernel_SPI'] and fuzz['ABI_and_memory_guards']
        assert fuzz['unchanged_SPI_and_OAM'] and fuzz['failure_output_unchanged'] and not fuzz['original_ROM_movement_coverage_added']
        for value in (unit,rows,faults,displays,begin,fuzz):
            assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
        for value in (unit,displays,begin):assert value['new_static_SRAM_bytes']==value['new_SPI_bytes']==0
        for value in (rows,faults,displays,begin,fuzz):
            assert not value['field469_verified'] and not value['whole_bout_pacing_verified']
        comparisons.append(dict(compiler=cc,previous_mapper_and_rows_clocks=old,mapper_and_groups_begin_clocks=40341,
            row_phase_clocks=cost,total_clocks=cost+40341,reduction_including_setup=1-(cost+40341)/old,
            selected_row_component_stack=stack,fuzz_row_component_stack=fuzz_stack,reference_fuzz_stack=ref_stack,
            component_flash=flash,instruction_profile=rows['Sandman_row_phase_instruction_profile']))
    allocated=report(ROOT/'build/native-referee-ready-allocated-v75/validation.json')
    assert allocated['minimum_free_bytes']==20791 and allocated['cases'][11]['free_bytes']==30758
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_field_groups.md'):bind(path)
    for path,expected in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==expected,path
    value=dict(passed=True,all_selected_functional_component_tests_passed=True,
        all_component_tests_passed=False,all_timing_gates_passed=False,goal_complete=False,
        ship_eligible=False,new_release=False,previous_checkpoint='native-motion-verification-v79.json',
        previous_goal_turn='progress',current_goal_turn='progress',release_sha256=prior['release_sha256'],
        capacity=131072,minimum_free_bytes=20791,Sandman_free_bytes=30758,
        foreground_field_group_preparation_in_assembly=True,shared_workspace_bytes=448,
        mapper_line_comparisons_per_compiler=636240,foreground_captured_rows_per_compiler=61200,
        C_ASM_differential_cases_per_compiler=1603,row_instruction_faults_per_compiler=1858,
        Begin_SPI_faults_per_compiler=236,Begin_group_instruction_faults_per_compiler=134,
        full_native_frontend_integrated=False,all_performance_critical_elements_in_assembly=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False,field469_handoff_verified=False,
        whole_bout_pacing_verified=False,whole_game_preparation_deadline_verified=False,
        whole_game_content_and_state_coverage_verified=False,full_ISR_and_upper_screen_verified=False,
        new_original_ROM_movement_proof=False,comparisons=comparisons,
        packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(value,indent=2)+'\n')
    print('VERIFIED v80:',len(bindings),'bindings; field groups/keys/fuzz/fault gates PASS; speed gate FAILS; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
