#!/usr/bin/env python3
"""Bind packed ASM Mac dispatch with real allocated SPI motion scripts."""
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT/'build/native-motion-verification-v84.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path,expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or expected == digest,path
        assert bindings.get(str(path),digest) == digest,path
        bindings[str(path)] = digest
        return raw

    def report(path):
        value = json.loads(bind(path))
        assert value['passed'],path
        for source,digest in value['source_bindings'].items():
            bind(source,digest)
        return value

    prior = report(ROOT/'build/native-motion-verification-v83.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    inputs = set()
    results = {False:set(),True:set()}
    comparisons = []
    for cc,old,new,stack,reference_stack,flash,trace_old,trace_new,trace_flash in (
        ('avr',20364379,15212471,74,78,5152,21165336,16013428,5336),
        ('gcc16',19684597,15015938,70,74,4990,20426209,15757550,5176),
    ):
        for trace in (False,True):
            tag = ('trace-' if trace else '')+cc
            folder = ROOT/f'build/native-mac-packed-movement-{tag}-v84'
            value = report(folder/'validation.json')
            assert value['seed'] == 0x4698302 and value['trajectories'] == 194
            assert value['matching_updates'] == 18624 and value['frames_per_trajectory'] == 96
            assert value['random_streams'] == 32 and value['dispatch_trace'] == trace
            assert value['matches_executed'] == list(range(14))
            assert value['packed_RAM_bytes'] == 816 and value['capacity'] == 131072
            assert value['ignored_packed_bytes'] == ([0x62] if trace else [0x62,0xee,0xef])
            assert value['C_API_guard_and_error_bank_restore_cases'] == len(value['API_cases']) == 13
            assert {case['result'] for case in value['API_cases']} == {0,1,2,4}
            for key in ('actual_original_ROM_and_C_AVR_and_ASM_AVR',
                        'actual_candidate_MacFrame_calls_ASM_selection','assembly_packed_MacFrame',
                        'retained_RAM_except_ignored_bytes_verified','all14_script_images_equal_ROM',
                        'real_kernel_SPI_and_sparse_reader','unchanged_SPI_images',
                        'input_driven_dodge_guard_duck_coverage_verified',
                        'explicit_renderer_acknowledgement','explicit_contact_wait_stimuli'):
                assert value[key],key
            assert value['epoch_corruptions_retried'] == 78 and value['SPI_receive_bytes'] == 94084
            assert value['minimum_SPI_read_gap'] == 17
            assert not value['resynchronization'] and not value['original_motion_script_in_flash']
            assert not value['production_SPI_script_timing_verified']
            cases = value['cases']
            assert len(cases) == 194 and all(case['frames'] == 96 for case in cases)
            labels = [case['label'].split('/')[0] for case in cases]
            assert {name:labels.count(name) for name in set(labels)} == dict(diagonal=72,hold=42,duck=2,status=46,fuzz=32)
            assert {match:sum(c['match'] == match for c in cases) for match in range(14)} == {
                match:14 if match<12 else 13 for match in range(14)}
            assert {3,5,7,14} <= set(value['input_driven_script_statuses'])
            holds = [case for case in cases if case['label'].startswith(('hold/1/','hold/2/'))]
            assert len(holds) == 12
            for case in holds:
                right = case['label'].startswith('hold/1/')
                assert (97 if right else 96) in case['observed_poses']
                assert (153 if right else 199) in case['observed_positions']
                assert case['final_status'] == (2 if case['tired'] else 1)
            assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
            assert not value['full_movement_mechanics_verified'] and not value['field469_verified']
            assert not value['whole_bout_pacing_verified']
            stats = value['statistics']
            assert stats['PO_TableReset'] == dict(calls=388,total_clocks=79312,maximum_clocks=361,maximum_stack_bytes=7)
            for name in ('PO_ReferenceInput_Poll','PO_Input_Poll'):
                assert stats[name]['calls'] == 18624
            for name in ('PO_CFight_MacFrame','PO_NativePackedMac_Frame'):
                assert stats[name]['calls'] == 18637
            assert stats['PO_Input_Poll']['maximum_stack_bytes'] == 0
            assert stats['PO_NativePackedMac_Frame']['maximum_stack_bytes'] == stack+2*trace
            assert stats['PO_CFight_MacFrame']['maximum_stack_bytes'] == reference_stack+2*trace
            actual_old = stats['PO_ReferenceInput_Poll']['total_clocks']+stats['PO_CFight_MacFrame']['total_clocks']+39656
            actual_new = stats['PO_Input_Poll']['total_clocks']+stats['PO_NativePackedMac_Frame']['total_clocks']+39656
            assert actual_old == (trace_old if trace else old)
            assert actual_new == (trace_new if trace else new)
            # Inspect the actual bound ELF rather than infer component size
            # from source lines or include reference code as a target fit.
            sections = {}
            for line in subprocess.check_output([tool('avr-size'),'-A',str(folder/'movement.elf')],text=True).splitlines():
                columns = line.split()
                if len(columns) == 3 and columns[0].startswith('.'):
                    sections[columns[0]] = int(columns[1])
            assert sections['.text'] == (trace_flash if trace else flash)
            assert sections['.data'] == 2 and sections['.bss'] == 35
            symbols = [line.split() for line in subprocess.check_output([tool('avr-nm'),'-S',str(folder/'movement.elf')],text=True).splitlines()]
            dispatcher = [row for row in symbols if row[-1] == 'PO_NativePackedMac_Frame']
            assert len(dispatcher) == 1 and int(dispatcher[0][1],16) == 74
            assert not any(row[-1] == 'po_mac_sequence_data' for row in symbols)
            inputs.add(value['input_stream_sha256'])
            results[trace].add(value['result_stream_sha256'])
            comparisons.append(dict(compiler=cc,dispatch_trace=trace,
                                    C_timed_clocks_including_reset=actual_old,
                                    ASM_input_dispatch_timed_clocks_including_reset=actual_new,
                                    reduction=1-actual_new/actual_old,statistics=stats,
                                    linked_dual_reference_text_bytes=sections['.text']))
    assert len(inputs) == 1 and all(len(values) == 1 for values in results.values())
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_mac_packed_movement.md'):
        bind(path)
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest,path
    result = dict(passed=True,all_selected_functional_component_tests_passed=True,
                  all_component_tests_passed=False,all_timing_gates_passed=False,
                  goal_complete=False,ship_eligible=False,new_release=False,
                  previous_checkpoint='native-motion-verification-v83.json',
                  previous_goal_turn='progress',current_goal_turn='progress',
                  release_sha256=prior['release_sha256'],capacity=131072,
                  minimum_free_bytes=20791,Sandman_free_bytes=30758,
                  Mac_packed_dispatch_in_assembly=True,dispatcher_text_bytes=74,
                  packed_input_bytes=816,real_allocated_SPI_scripts=True,
                  movement_stage_updates_per_compiler_per_trace=18624,
                  epoch_corruptions_retried_per_report=78,
                  new_original_ROM_packed_SPI_movement_stage_proof=True,
                  full_movement_mechanics_verified=False,
                  full_native_frontend_integrated=False,
                  all_performance_critical_elements_in_assembly=False,
                  full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
                  physical_IRQ_SPI_admission_verified=False,field469_handoff_verified=False,
                  whole_bout_pacing_verified=False,whole_game_preparation_deadline_verified=False,
                  whole_game_content_and_state_coverage_verified=False,
                  full_ISR_and_upper_screen_verified=False,
                  comparisons=comparisons,packaging_requirement=prior['packaging_requirement'],
                  source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v84:',len(bindings),'bindings; packed SPI movement-stage gates PASS; goal ACTIVE / INCOMPLETE')


if __name__ == '__main__':
    main()
