#!/usr/bin/env python3
"""Bind the complete ASM packed Mac sequence without a whole-game claim."""
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v85.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings={}

    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert expected is None or expected==digest,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest
        return raw

    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for source,digest in value['source_bindings'].items():bind(source,digest)
        return value

    prior=report(ROOT/'build/native-motion-verification-v84.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    profile=report(ROOT/'build/native-mac-sequence-profile-v85/validation.json')
    costs=profile['candidate_instruction_costs']
    assert sum(costs.values())==profile['statistics']['PO_NativePackedMac_Frame']['total_clocks']
    assert costs['PO_MacSequence_Frame']==1102495 and costs['PO_TableByte']==1375098
    expected_kinds={'all-command-bytes':2048,'all-sound-bytes':1536,'all-RNG-thresholds':4096,
        'guard-history':240,'contact-wait-and-wrap':32,'all-zero-page-writes':512,
        'index-zero-fallthroughs':56,'countdown':256,'inactive':256,'seeded-command-fuzz':4096,
        'command-budget-limits':4,'all-start-statuses-all-images':1792,
        'logical-size-boundaries':40,'READ-address-domains':18}
    comparisons=[]
    for cc,old,new,trace_old,trace_new,text,trace_text,unit_Cstack,flash_C,flash_ASM in (
        ('avr',15212471,13923719,16013428,14379713,6824,7194,68,4538,3646),
        ('gcc16',15015938,13624328,15757550,14098949,6660,7036,64,4412,3644),
    ):
        for trace in (False,True):
            tag=('trace-' if trace else '')+cc
            folder=ROOT/f'build/native-mac-sequence-movement-{tag}-v85'
            movement=report(folder/'validation.json')
            previous=report(ROOT/f'build/native-mac-packed-movement-{tag}-v84/validation.json')
            assert movement['complete_assembly_Mac_sequence'] and movement['assembly_packed_MacFrame']
            for key in ('matching_updates','trajectories','frames_per_trajectory','cases','API_cases',
                        'input_stream_sha256','result_stream_sha256','matches_executed',
                        'observed_script_statuses','input_driven_script_statuses',
                        'C_API_guard_and_error_bank_restore_cases','epoch_corruptions_retried',
                        'SPI_receive_bytes','minimum_SPI_read_gap'):
                assert movement[key]==previous[key],key
            assert movement['matching_updates']==18624 and movement['trajectories']==194
            assert movement['seed']==0x4698302 and movement['dispatch_trace']==trace
            assert movement['real_kernel_SPI_and_sparse_reader'] and movement['unchanged_SPI_images']
            assert movement['matches_executed']==list(range(14)) and movement['all14_script_images_equal_ROM']
            assert movement['epoch_corruptions_retried']==78 and movement['SPI_receive_bytes']==94084
            assert not movement['resynchronization'] and not movement['original_motion_script_in_flash']
            stats=movement['statistics']
            assert stats['PO_NativePackedMacSequence_MacFrame']['maximum_stack_bytes']==51
            assert stats['PO_TableReset']['total_clocks']==79700 and stats['PO_TableReset']['calls']==388
            actual=stats['PO_Input_Poll']['total_clocks']+stats['PO_NativePackedMacSequence_MacFrame']['total_clocks']+39850
            assert actual==(trace_new if trace else new)
            unit=report(ROOT/f'build/native-mac-sequence-unit-{tag}-v85/validation.json')
            assert unit['seed']==0x4698501 and unit['cases']==14982 and unit['cases_by_kind']==expected_kinds
            assert unit['executed_ROM_cases']==13079 and unit['C_only_cases']==1903
            assert unit['error_results']=={'0':13113,'2':1844,'1':20,'3':5}
            assert unit['original_command_handlers_verified']==36 and unit['all_original_command_handlers_executed']
            assert unit['synthetic_unretained_ROM_read_cases']==2
            assert unit['synthetic_unretained_ROM_reads']=={'0x602':1,'0x200':1}
            assert unit['epoch_corruptions_retried']==32 and unit['dispatch_trace']==trace
            assert unit['ABI_packed_bounds_stack_SPI_guards'] and unit['unchanged_SPI_images']
            assert unit['full_physical_C_ASM_RAM_match']
            assert unit['statistics']['PO_NativePackedMacSequence_Frame']['maximum_stack_bytes']==45
            assert unit['statistics']['PO_MacSequence_Frame']['maximum_stack_bytes']==unit_Cstack+2*trace
            assert unit['statistics']['PO_NativePackedMacSequence_Frame']['maximum_clocks']==(68834 if trace else 57570)
            # The initial GCC7 smoke and final full run share identical code.
            if cc=='avr' and not trace:
                assert bind(ROOT/'build/native-mac-sequence-movement-smoke-v85/movement.bin')==bind(folder/'movement.bin')
            for value in (movement,unit):
                assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
                assert not value['full_movement_mechanics_verified'] and not value['field469_verified']
                assert not value['whole_bout_pacing_verified']
            sizes=[line.split() for line in subprocess.check_output([tool('avr-nm'),'-S',str(folder/'movement.elf')],text=True).splitlines()]
            code=[row for row in sizes if row[-1]=='PO_NativePackedMacSequence_Frame']
            assert len(code)==1 and int(code[0][1],16)==(1702 if trace else 1606)
            sections={}
            for line in subprocess.check_output([tool('avr-size'),'-A',str(folder/'movement.elf')],text=True).splitlines():
                row=line.split()
                if len(row)==3 and row[0].startswith('.'):sections[row[0]]=int(row[1])
            assert sections['.text']==(trace_text if trace else text) and sections['.data']==2 and sections['.bss']==35
            comparisons.append(dict(compiler=cc,trace=trace,previous_stage_clocks=trace_old if trace else old,
                                    current_stage_clocks=actual,reduction=1-actual/(trace_old if trace else old),
                                    stage_stack=51,sequence_stack=45,statistics=stats))
        link=report(ROOT/f'build/native-mac-sequence-link-{cc}-v85/validation.json')
        assert link['dual_binary_reproduced'] and not link['dispatch_trace']
        assert link['C_sequence_stage']['flash']==flash_C and link['ASM_sequence_stage']['flash']==flash_ASM
        assert link['flash_reduction']==flash_C-flash_ASM and link['ASM_sequence_stage']['bss']==34
        assert not link['complete_target_fit_verified'] and not link['dead_stripped_links_runtime_verified']
        assert not link['ship_eligible']
    for trace in (False,True):
        a=report(ROOT/f'build/native-mac-sequence-unit-{"trace-" if trace else ""}avr-v85/validation.json')
        b=report(ROOT/f'build/native-mac-sequence-unit-{"trace-" if trace else ""}gcc16-v85/validation.json')
        assert a['case_result_sha256']==b['case_result_sha256']
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_mac_sequence.md'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,all_selected_functional_component_tests_passed=True,
        all_component_tests_passed=False,all_timing_gates_passed=False,goal_complete=False,
        ship_eligible=False,new_release=False,previous_checkpoint='native-motion-verification-v84.json',
        previous_goal_turn='progress',current_goal_turn='progress',release_sha256=prior['release_sha256'],
        capacity=131072,minimum_free_bytes=20791,Sandman_free_bytes=30758,
        complete_packed_Mac_sequence_in_assembly=True,command_cases_per_configuration=14982,
        executed_ROM_command_cases_per_configuration=13079,linked_movement_updates_per_configuration=18624,
        new_original_ROM_sequence_and_movement_stage_proof=True,
        full_movement_mechanics_verified=False,full_native_frontend_integrated=False,
        all_performance_critical_elements_in_assembly=False,full_target_flash_fit_verified=False,
        full_target_SRAM_and_stack_verified=False,physical_IRQ_SPI_admission_verified=False,
        field469_handoff_verified=False,whole_bout_pacing_verified=False,
        whole_game_preparation_deadline_verified=False,whole_game_content_and_state_coverage_verified=False,
        full_ISR_and_upper_screen_verified=False,comparisons=comparisons,
        packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v85:',len(bindings),'bindings; complete ASM sequence/ROM/fuzz gates PASS; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
