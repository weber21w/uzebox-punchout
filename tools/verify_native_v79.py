#!/usr/bin/env python3
"""Bind the ASM actor decoder and scratch lifetime without hiding failed gates."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v79.json'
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

    subprocess.run(['python3',str(ROOT/'tools/generate_native_actor_rows.py'),'--check'],check=True)
    prior=report(ROOT/'build/native-motion-verification-v78.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    comparisons=[]
    for cc,old,cost,stack,fuzz_stack,ref_stack,decode_stack,decode_ref,flash,maxrow,maxcall in (
        ('avr',459620,400897,140,214,250,149,161,42476,17816,50214),
        ('gcc16',456815,395981,139,231,231,166,178,43564,18032,48008),
    ):
        rows_path=ROOT/f'build/native-actor-fight-rows-{cc}-v79'
        faults_path=ROOT/f'build/native-actor-row-faults-{cc}-v79'
        rows=report(rows_path/'validation.json');faults=report(faults_path/'validation.json')
        for value in (rows,faults):
            assert value['assembly_actor_decoder'] and value['assembly_row_coordinator'] and value['per_field_ASM_mapper']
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
            assert sum(profile.values())==cost and profile['PO_NativeFightRows_ActorBuild']==120918
            assert profile['PO_NativeActor_Decode']==11709 and profile['PO_NativeRow_Foreground']==86962
            assert value['profiled_Sandman_rows']==144 and len(value['Sandman_mapper_and_rows'])==2
            for case in value['Sandman_mapper_and_rows']:
                assert case['begin_clocks']==36620 and case['row_clocks']==cost
                assert case['clocks']==cost+36620>124440 and case['SPI_payload_bytes']==962
                assert not case['complete_field_prepared']
        assert bind(rows_path/'rows.bin')==bind(faults_path/'rows.bin')
        assert faults['coordinator_instruction_boundaries']==565 and faults['actor_instruction_boundaries']==181
        assert faults['instruction_boundaries']==746 and faults['coordinator_epoch_and_close_faults']==1492
        assert faults['output_program_alias_cases']==5 and faults['interrupted_before_final_admission_rejects_atomically']
        assert not faults['frontend_publication_and_nested_IRQ_verified']
        requests=json.loads(bind(rows_path/'decode-requests.json'))
        assert len(requests)==208 and all(request[1]&32768 for request in requests)
        fuzz=report(ROOT/f'build/native-actor-rows-fuzz-{cc}-v79/validation.json')
        assert fuzz['seed']==0x4697801 and fuzz['captured_fields']==56 and fuzz['synthetic_OAM_fields']==64
        assert fuzz['compared_rows']==1603 and fuzz['accepted_rows']==1182 and fuzz['rejected_rows']==421
        assert fuzz['warm_row_calls']==1320 and fuzz['alias_boundary_cases']==122
        assert fuzz['maximum_component_stack_bytes']==fuzz['maximum_row_stack_bytes']==fuzz_stack
        assert fuzz['maximum_reference_component_stack_bytes']==fuzz['maximum_reference_row_stack_bytes']==ref_stack
        assert fuzz_stack<=ref_stack
        assert fuzz['actual_C_and_ASM_AVR_and_kernel_SPI'] and fuzz['ABI_and_memory_guards']
        assert fuzz['unchanged_SPI_and_OAM'] and fuzz['failure_output_unchanged'] and not fuzz['original_ROM_movement_coverage_added']
        decoder=report(ROOT/f'build/native-actor-decode-{cc}-v79/validation.json')
        assert decoder['seed']==0x4697901 and decoder['cases']==34686
        assert decoder['accepted']==29900 and decoder['rejected']==4786
        assert decoder['all_Mac_glyph_fine_addresses']==4104 and decoder['all_referee_glyph_fine_match_cases']==5152
        assert decoder['all_referee_clip_requests']==23920 and decoder['physical_program_cases']==1332
        assert decoder['physical_flag_values']==[0,1,2,3,6,7,11,15,17,19,23,27,31]
        assert decoder['cases_by_kind']['physical-resident']==552 and decoder['cases_by_kind']['physical-synthetic']==128
        assert decoder['cases_by_kind']['physical-malformed']==640
        assert decoder['actual_C_and_ASM_AVR_and_kernel_SPI'] and decoder['ABI_input_output_and_SPI_guards']
        assert decoder['failure_output_unchanged'] and decoder['new_static_SRAM_bytes']==decoder['new_SPI_bytes']==0
        assert decoder['maximum_component_stack_bytes']==decode_stack and decoder['reference_component_stack_bytes']==decode_ref
        assert not decoder['original_ROM_movement_coverage_added']
        for value in (rows,faults,fuzz,decoder):
            assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
            assert not value['field469_verified'] and not value['whole_bout_pacing_verified']
        comparisons.append(dict(compiler=cc,previous_mapper_and_rows_clocks=old,mapper_begin_clocks=36620,
            row_phase_clocks=cost,total_clocks=cost+36620,reduction_including_setup=1-(cost+36620)/old,
            selected_row_component_stack=stack,fuzz_row_component_stack=fuzz_stack,reference_fuzz_stack=ref_stack,
            component_flash=flash,instruction_profile=rows['Sandman_row_phase_instruction_profile']))
    allocated=report(ROOT/'build/native-referee-ready-allocated-v75/validation.json')
    assert allocated['minimum_free_bytes']==20791 and allocated['cases'][11]['free_bytes']==30758
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_actor_decode.md'):bind(path)
    for path,expected in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==expected,path
    value=dict(passed=True,all_selected_functional_component_tests_passed=True,
        all_component_tests_passed=False,all_timing_gates_passed=False,goal_complete=False,
        ship_eligible=False,new_release=False,previous_checkpoint='native-motion-verification-v78.json',
        previous_goal_turn='progress',current_goal_turn='progress',release_sha256=prior['release_sha256'],
        capacity=131072,minimum_free_bytes=20791,Sandman_free_bytes=30758,
        actor_program_decoder_in_assembly=True,coordinator_frame_bytes=45,output_alias_frame_bytes=61,
        broader_fuzz_GCC16_stack_regression_removed=True,C_ASM_differential_cases_per_compiler=1603,
        decoder_cases_per_compiler=34686,instruction_faults_per_compiler=1492,
        full_native_frontend_integrated=False,all_performance_critical_elements_in_assembly=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False,field469_handoff_verified=False,
        whole_bout_pacing_verified=False,whole_game_preparation_deadline_verified=False,
        whole_game_content_and_state_coverage_verified=False,full_ISR_and_upper_screen_verified=False,
        new_original_ROM_movement_proof=False,comparisons=comparisons,
        packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(value,indent=2)+'\n')
    print('VERIFIED v79:',len(bindings),'bindings; actor/stack/fuzz/fault gates PASS; speed gate FAILS; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
