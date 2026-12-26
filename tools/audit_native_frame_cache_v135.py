#!/usr/bin/env python3
"""Bind owned-capture cache, assembly reader, executed-ROM behavior and CPU cost."""
import hashlib
import json
from pathlib import Path

from generate_native_frame_cache_v135 import storage, transform
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-frame-cache-verification-v135.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected, path
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    def report(path):
        value = json.loads(bind(path));assert value['passed'], path
        for path, digest in value['source_bindings'].items():
            if path in bindings:assert bindings[path] == digest, path
            else:bind(path, digest)
        return value

    previous = report(ROOT / 'build/native-resident-frame-verification-v134.json')
    assert not previous['goal_complete'] and not previous['ship_eligible']
    comparisons = []
    expected_counts = {'resident-script-byte': 31405, 'interleaved-Mac-cache-hit': 1966,
                       'stream-guard': 5, 'private-domain-guard': 4, 'selected-match-namespace': 13,
                       'all-owner-byte-values': 256, 'epoch-retry-or-completed-owned-data': 12,
                       'owner-rejection-and-fresh-recovery': 4}
    for cc, flash, reference_flash, resident_flash in (('avr', 30610, 43034, 30136), ('gcc16', 30888, 43288, 30650)):
        folder = ROOT / f'build/native-frame-cache-core-{cc}-v135'
        build = report(folder / 'validation.json')
        unit = report(ROOT / f'build/native-frame-cache-unit-{cc}-v135/validation.json')
        ownership = report(ROOT / f'build/native-frame-cache-ownership-{cc}-v135/validation.json')
        assert build['flash_bytes'] == flash and build['private_frame_cache_lookup_in_ASM']
        assert build['frame_cache_offset'] == 20 and build['frame_cache_bytes'] == 20 and build['frame_cache_payload_bytes'] == 16
        assert build['frame_VM_bytes'] == 44 and build['existing_dead_capture_bytes_reused']
        assert build['cache_key'] == 'full aligned virtual block and selected match' and build['cache_ready_last']
        assert build['shared_Mac_table_cache_not_evicted'] and build['generic_C_sources_unchanged']
        assert build['additional_SPI_allocation'] == build['additional_static_SRAM'] == build['additional_caller_SRAM'] == 0
        assert not build['production_selected'] and not build['complete_application_fit_verified']
        assert '-DPO_ATLAS_RENDERER=1' in build['C_flags'] and '-DPO_DIAGNOSTICS=0' in build['C_flags']
        oldfolder = ROOT / f'build/native-mac-core-asm-{cc}-v86'
        for name in [f'PunchOutBank{bank}FrameCommands.c' for bank in range(6)] + ['PunchOutFrameCommandVM.c']:
            assert bind(folder / name).decode() == transform(bind(oldfolder / name).decode(), name), name
        assert bind(folder / 'NativeFrameScriptStorage.c').decode() == storage(bind(ROOT / 'src/PlayableStorage.c').decode())
        for path in oldfolder.glob('*.c'):
            if path.name not in [f'PunchOutBank{bank}FrameCommands.c' for bank in range(6)] + ['PunchOutFrameCommandVM.c']:
                assert bind(folder / path.name) == bind(path), path.name
        program, symbols = load(folder / 'core.elf')
        assert all(n in symbols for n in ('PO_NativeFrameScript_Read', 'PO_NativeFrameScript_ReadBlock', 'PO_TableByte'))
        assert symbols['PO_MacSequence_Frame'] == symbols['PO_NativePackedMacSequence_Frame']
        assert symbols['PO_Input_Poll'] == symbols['PO_NativeMacPackedInput_Poll']
        assert not any('kFrameScriptBank' in n for n in symbols)
        assert any(op in ('call', 'rcall') and target == symbols['PO_NativeFrameScript_Read'] for op, args, width, target in program.values())
        assert any(op in ('call', 'rcall') and target == symbols['PO_NativeFrameScript_ReadBlock'] for op, args, width, target in program.values())
        assert symbols['__data_end'] - symbols['__data_start'] == 2 and symbols['__bss_end'] - symbols['__bss_start'] == 35
        assert unit['counts'] == expected_counts and unit['cases'] == 33665
        for claim in ('actual_linked_reference_reader_and_ASM_and_kernel_SPI',
                      'all31405_resident_script_bytes_match_reference_and_original_ROM', 'exact_full_block_and_selected_match_key',
                      'cache_payload_original_ROM_checked', 'all256_owner_byte_values_preserved',
                      'ready_zero_during_all_physical_reads', 'all_injections_reached',
                      'shared_Mac_cache_unchanged_and_still_hits', 'only_inactive_capture_bytes20_to39_written',
                      'physical_ABI_stack_zero_register_bounds_verified', 'no_SPI_writes_or_image_changes'):
            assert unit[claim]
        assert unit['result_sha256'] == '95a1d354f390f8a6018c193841119ec665675f80e9038848ae2cc4c48142f919'
        assert unit['maximum_stack_bytes']['PO_NativeFrameScript_Read'] == (26 if cc == 'avr' else 22)
        assert ownership['exact_VM_layout_verified'] and ownership['original_VM_bytes'] == 44
        assert ownership['reused_capture_bytes'] == [20, 39] and ownership['all_other_capture_bytes_unchanged'] == [40, 43]
        assert sum(c['accepted'] for c in ownership['configurations']) == 1 and len(ownership['configurations']) == 5
        assert all(c['accepted'] == (c['atlas'] == 1 and c['diagnostics'] == 0) for c in ownership['configurations'])
        assert all(c['no_compiled_capture_field_access'] for c in ownership['compiled_consumers'])
        assert ownership['compiled_consumers'][0]['body_empty'] and not ownership['compiled_consumers'][1]['body_empty']
        assert ownership['compiled_consumers'][1]['unrelated_belly_timer_assignment_preserved']
        totals = [0, 0, 0];suites = [];matching = 0
        for suite in ('roster', 'directions', 'recovery', 'pressure'):
            value = report(ROOT / f'build/native-frame-cache-{suite}-{cc}-v135/validation.json')
            prior = report(ROOT / f'build/native-resident-frame-{suite}-{cc}-v134/validation.json')
            assert value['cases'] == prior['cases'] and value['compared_fields'] == prior['compared_fields']
            assert value['matching_updates'] == prior['matching_updates']
            assert value['core_bytes'] == 1172 and value['all_active_frame_VM_state_and_pointer_provenance_compared']
            assert value['only_cache20_to39_excluded'] and value['private_frame_cache_payload_and_namespace_checked']
            assert value['resident_frame_scripts_executed'] and value['full_core_logic_executed']
            assert value['prior_queue_display_mirrors_verified'] and value['gameplay_mirrors_verified']
            for claim in ('resynchronization', 'invincible', 'field469_verified', 'whole_bout_pacing_verified',
                          'full_movement_mechanics_verified', 'full_native_frontend', 'ship_eligible'):
                assert not value[claim]
            current, reference = value['statistics'][1], value['statistics'][0]
            assert reference == prior['statistics'][0]
            assert reference['ASM'] and current['ASM'] and reference['flash'] == reference_flash and current['flash'] == flash
            assert reference['calls'] == current['calls'] == prior['statistics'][1]['calls']
            oldclock = prior['statistics'][1]['clocks']['PO_CoreTest_Frame'];newclock = current['clocks']['PO_CoreTest_Frame']
            assert newclock < oldclock
            totals[0] += reference['clocks']['PO_CoreTest_Frame'];totals[1] += oldclock;totals[2] += newclock
            matching += value['matching_updates']
            run = ROOT / f'build/native-frame-cache-{suite}-{cc}-v135'
            for case in value['cases']:
                tag = f"m{case['match']:02}-{case['scenario']}-{case['profile']}"
                for suffix in ('.entry', '.inputs', '.json'):
                    assert bind(run / (tag + suffix)) == bind(ROOT / f'build/native-resident-frame-{suite}-{cc}-v134' / (tag + suffix))
            suites.append(dict(suite=suite, updates=value['matching_updates'], reference_clocks=reference['clocks']['PO_CoreTest_Frame'],
                               v134_clocks=oldclock, current_clocks=newclock, saved_vs_v134=oldclock - newclock,
                               old_maximum_stack=reference['maximum_stack_bytes'], current_maximum_stack=current['maximum_stack_bytes']))
        assert matching == 12480
        comparisons.append(dict(compiler=cc, core_flash=flash, flash_saved_vs_flash_scripts=reference_flash - flash,
                                flash_added_vs_v134=flash - resident_flash, core_bytes=1172, component_static_bytes=37,
                                direct_cases=33665, direct_reader_stack=unit['maximum_stack_bytes']['PO_NativeFrameScript_Read'],
                                ROM_updates=matching, flash_script_core_clocks=totals[0], v134_core_clocks=totals[1], current_core_clocks=totals[2],
                                saved_clocks_vs_v134=totals[1] - totals[2], core_clock_increase_vs_flash_scripts=totals[2] / totals[0] - 1,
                                suites=suites))
    for suite in ('roster', 'directions', 'recovery', 'pressure'):
        a = report(ROOT / f'build/native-frame-cache-{suite}-avr-v135/validation.json')
        b = report(ROOT / f'build/native-frame-cache-{suite}-gcc16-v135/validation.json')
        assert a['cases'] == b['cases'] and a['compared_fields'] == b['compared_fields']
    for path in (Path(__file__), ROOT / 'tools/build_native_frame_cache_v135.py', ROOT / 'tools/generate_native_frame_cache_v135.py',
                 ROOT / 'tools/test_native_frame_cache_v135.py', ROOT / 'tools/test_native_frame_cache_ownership_v135.py',
                 ROOT / 'tools/test_native_frame_cache_core_v135.py', ROOT / 'tools/test_native_frame_cache_directions_v135.py',
                 ROOT / 'src/NativeFrameScriptCache.h', ROOT / 'src/NativeFrameScriptCache.s', ROOT / 'docs/native_frame_cache_v135.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, expected in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    value = dict(passed=True, previous_goal_turn='progress', component_only=True, goal_complete=False, ship_eligible=False,
                 production_selected=False, new_release=False, private_frame_reader_in_ASM=True, generic_C_sources_unchanged=True,
                 existing_capture_storage_reused=[20, 39], additional_static_SRAM=0, additional_caller_SRAM=0, additional_SPI_allocation=0,
                 full_owner_byte_domain_preserved=True, full_block_and_owner_key=True, ready_last=True,
                 immutable_ROM_cache_survives_epoch_changes_in_exclusively_owned_storage=True,
                 shared_Mac_cache_not_evicted=True, original_ROM_updates_per_compiler=12480, direct_cases_per_compiler=33665,
                 no_resynchronization_invincibility_or_call_hooks=True, all_actual_RAM_and_active_VM_state_equal=True,
                 all_critical_code_in_ASM=False, whole_target_fit_verified=False, physical_ISR_SPI_admission_verified=False,
                 field469_and_whole_bout_pacing_verified=False, full_Mac_movement_state_coverage_verified=False,
                 single_padded_UZE_dependency_requirement_preserved=True, comparison=comparisons,
                 release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('PASS owned ASM frame cache:', len(bindings), 'bindings;33665 direct and12480 ROM cases/compiler; goal INCOMPLETE', flush=True)


if __name__ == '__main__':main()
