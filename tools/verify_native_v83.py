#!/usr/bin/env python3
"""Bind executed-ROM ASM input and linked movement-stage proofs."""
import hashlib
import json
from pathlib import Path

from generate_native_mac_packed_input import generate

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT/'build/native-motion-verification-v83.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path,expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected,path
        assert bindings.get(str(path),digest) == digest,path
        bindings[str(path)] = digest
        return raw

    def report(path):
        value = json.loads(bind(path))
        assert value['passed'],path
        for source,digest in value['source_bindings'].items():
            bind(source,digest)
        return value

    prior = report(ROOT/'build/native-motion-verification-v82.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    assert bind(ROOT/'src/NativeMacPackedInputBase.inc').decode() == generate()
    comparisons = []
    input_hashes,result_hashes,packed_hashes,movement_inputs,movement_results = set(),set(),set(),set(),set()
    kinds = {'button-history':13824,'pending-priority':3584,'staggered-diagonal':6912,
             'seeded-state-fuzz':8192,'buffer-size-boundaries':22}
    for cc in ('avr','gcc16'):
        direct = []
        for kind in ('input','packed-input'):
            value = report(ROOT/f'build/native-mac-{kind}-{cc}-v83/validation.json')
            direct.append(value)
            assert value['cases'] == 32534 and value['executed_ROM_cases'] == 32523
            assert value['C_only_buffer_guard_cases'] == 11 and value['cases_by_kind'] == kinds
            assert value['seed'] == 0x4698301 and value['seeded_state_fuzz_cases'] == 8192
            assert value['staggered_diagonal_sequences'] == 144
            assert value['all_button_values'] == list(range(256))
            assert value['actual_C_and_ASM_AVR'] and value['ABI_RAM_bounds_and_stack_guards']
            assert value['ASM_no_stack_or_static_or_SPI']
            assert value['original_ROM_entry_points'] == [0xafc4,0x8121]
            input_hashes.add(value['input_stream_sha256'])
            prefix = 'PO_NativeMacPackedInput_' if kind == 'packed-input' else 'PO_NativeMacInput_'
            for mode,calls,total,maximum in (('Poll',14475,1784711,151),('SelectFight',18059,760773,111)):
                stat = value['statistics'][prefix+mode]
                assert stat == dict(calls=calls,total_clocks=total,maximum_clocks=maximum,maximum_stack_bytes=0)
            if kind == 'packed-input':
                assert value['physical_RAM_bytes'] == 816 and value['packed_RAM_layout']
                assert value['existing_input_ABI_aliases_verified']
                packed_hashes.add(value['result_stream_sha256'])
            else:
                result_hashes.add(value['result_stream_sha256'])
            assert not value['downstream_Mac_script_and_animation_verified']
        movement = report(ROOT/f'build/native-mac-movement-{cc}-v83/validation.json')
        assert movement['seed'] == 0x4698302 and movement['trajectories'] == 194
        assert movement['frames_per_trajectory'] == 96 and movement['matching_updates'] == 18624
        assert movement['random_streams'] == 32
        assert len(movement['cases']) == 194 and all(case['frames'] == 96 for case in movement['cases'])
        labels = [case['label'].split('/')[0] for case in movement['cases']]
        assert {name:labels.count(name) for name in set(labels)} == dict(diagonal=72,hold=42,duck=2,status=46,fuzz=32)
        assert movement['actual_original_ROM_and_C_AVR_and_ASM_AVR']
        assert movement['actual_candidate_MacFrame_calls_ASM_selection']
        assert not movement['resynchronization'] and movement['explicit_renderer_acknowledgement']
        assert movement['explicit_contact_wait_stimuli'] and movement['original_motion_script_in_flash']
        assert not movement['production_SPI_script_timing_verified']
        assert movement['input_driven_dodge_guard_duck_coverage_verified']
        assert {3,5,7,14} <= set(movement['input_driven_script_statuses'])
        holds = [case for case in movement['cases'] if case['label'].startswith(('hold/1/','hold/2/'))]
        assert len(holds) == 12
        for case in holds:
            right = case['label'].startswith('hold/1/')
            assert (97 if right else 96) in case['observed_poses']
            assert (153 if right else 199) in case['observed_positions']
            assert case['final_status'] == (2 if case['tired'] else 1)
        movement_inputs.add(movement['input_stream_sha256'])
        movement_results.add(movement['result_stream_sha256'])
        for value in (*direct,movement):
            assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
            assert not value['full_movement_mechanics_verified']
            assert not value['field469_verified'] and not value['whole_bout_pacing_verified']
        stats = movement['statistics']
        old = sum(stats[name]['total_clocks'] for name in ('PO_Input_Poll','PO_CFight_MacFrame'))
        new = sum(stats[name]['total_clocks'] for name in ('PO_NativeMacInput_Poll','PO_ASMFight_MacFrame'))
        assert new < old
        comparisons.append(dict(compiler=cc,raw_input_statistics=direct[0]['statistics'],
                                packed_input_statistics=direct[1]['statistics'],
                                movement_stage_statistics=stats,
                                movement_stage_total_clocks_C=old,movement_stage_total_clocks_ASM_input=new,
                                movement_stage_reduction=1-new/old))
    assert all(len(values) == 1 for values in (input_hashes,result_hashes,packed_hashes,movement_inputs,movement_results))
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_mac_input.md'):
        bind(path)
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest,path
    result = dict(passed=True,all_selected_functional_component_tests_passed=True,
                  all_component_tests_passed=False,all_timing_gates_passed=False,
                  goal_complete=False,ship_eligible=False,new_release=False,
                  previous_checkpoint='native-motion-verification-v82.json',
                  previous_goal_turn='progress',current_goal_turn='progress',
                  release_sha256=prior['release_sha256'],capacity=131072,
                  minimum_free_bytes=20791,Sandman_free_bytes=30758,
                  Mac_input_history_and_selection_in_assembly=True,
                  packed_input_bytes=816,existing_input_ABI_aliases_verified=True,
                  direct_cases_per_variant_per_compiler=32534,
                  ROM_direct_cases_per_variant_per_compiler=32523,
                  linked_movement_updates_per_compiler=18624,
                  new_original_ROM_movement_stage_proof=True,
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
    print('VERIFIED v83:',len(bindings),'bindings; ROM/ASM input and movement-stage gates PASS; goal ACTIVE / INCOMPLETE')


if __name__ == '__main__':
    main()
