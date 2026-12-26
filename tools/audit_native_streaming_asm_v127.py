#!/usr/bin/env python3
"""Bind the checked ASM coordinator, differential results and measured limits."""
import hashlib
import json
from pathlib import Path
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-streaming-asm-verification-v127.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected, path
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    def report(path):
        value = json.loads(bind(path))
        assert value['passed'], path
        for source, digest in value['source_bindings'].items():
            if source in bindings:
                assert bindings[source] == digest, source
            else:
                bind(source, digest)
        return value

    previous = report(ROOT / 'build/native-streaming-verification-v126.json')
    assert not previous['ship_eligible'] and not previous['goal_complete']
    comparisons, digests = [], []
    expected_counts = {'row-dense': 512, 'row-all-Y': 288, 'row-cached': 288,
                       'row-empty': 8, 'row-fuzz': 256, 'row-guard-or-fault': 28,
                       'row-long-nonempty-span': 1, 'key-all-bounded-lengths': 306,
                       'key-guard': 23, 'key-copy-interruption': 12}

    def key(field):
        return tuple(field[k] for k in ('family', 'match', 'snapshot_file', 'snapshot', 'tired', 'buffer', 'wide'))

    def bounds(values):
        return [min(values), max(values)]

    for cc, fields, flash, stack in (('avr', 5, 61986, 409), ('gcc16', 20, 61414, 452)):
        build = report(ROOT / f'build/native-streaming-asm-{cc}-v127/validation.json')
        unit = report(ROOT / f'build/native-streaming-asm-unit-{cc}-v127/validation.json')
        live = report(ROOT / f'build/native-streaming-asm-live-{cc}-v127/validation.json')
        faults = report(ROOT / f'build/native-streaming-asm-faults-{cc}-v127/validation.json')
        proto = report(ROOT / f'build/native-streaming-broad-{cc}-v126/validation.json')
        old = report(ROOT / f'build/native-prepared-key-live-{cc}-v125/validation.json')
        oldbuild = report(ROOT / f'build/native-prepared-key-renderer-{cc}-v125/validation.json')
        assert build['streaming_foreground_coordinator_in_ASM'] and build['streaming_full_key_handoff_in_ASM']
        assert not build['foreground_coordinator_still_in_C'] and build['initialization_validation_still_in_C']
        assert build['private_foreground_arena_ABI'] == 214 and build['foreground_state_bytes'] == 349
        assert build['foreground_arena_allocation'] == 432 and build['work_arena_pointer_offset'] == 18
        assert build['shared_priority_aware_full_key'] and not build['original_full_foreground_table_produced']
        assert build['allocated_flash_bytes'] == flash
        assert build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping']
        assert not build['packed_v122_maps_integrated'] and not build['complete_application_fit_verified']
        assert next(s['bytes'] for s in build['sections'] if s['name'] == '.data') == 58
        _, symbols = load(ROOT / f'build/native-streaming-asm-{cc}-v127/renderer.elf')
        for name in ('PO_NativeStreamingForeground_Init', 'PO_NativeStreamingForeground_Row',
                     'PO_NativeStreamingForeground_RowReady', 'PO_NativeStreamingForeground_FullKey',
                     'PO_NativeStreamingForeground_Normalize', 'PO_NativeImmutableReusedFight_Visit'):
            assert name in symbols, name
        for name in ('PO_NativeStreamingForeground_RowSlow', 'PO_NativeStreamingForeground_RowSlowCReferenceUnused',
                     'PO_NativeStreamingForeground_FullKeyCReferenceUnused', 'PO_NativeForegroundSRAM_Fill',
                     'PO_NativeForegroundSRAM_Patch', 'PO_NativeForegroundPrepared_Key'):
            assert name not in symbols, name
        assert not unit['smoke_only'] and unit['actual_AVR'] and unit['cases'] == 1722
        assert unit['counts'] == expected_counts and sum(expected_counts.values()) == unit['cases']
        assert unit['vector_lookup_is_logged_mock'] and not unit['actual_kernel_SPI_executed']
        assert unit['mapper_full_selector_and_normalizer_execute_actual_AVR']
        assert unit['exact_C_return_state_outputs_ordered_keys_and_helper_calls']
        assert unit['source_OAM_job_and_caller_ABI_preserved']
        assert all(row['saved_min'] > 0 for row in unit['clock_ranges'].values())
        assert unit['clock_ranges']['row-cached']['ASM_min'] == unit['clock_ranges']['row-cached']['ASM_max'] == 224
        assert unit['actual_stack_bytes']['PO_NativeStreamingForeground_Row'] == 28
        assert unit['actual_stack_bytes']['PO_NativeStreamingForeground_FullKey'] == 12
        digests.append(unit['result_sha256'])
        assert len(live['fields']) == fields and live['profiles'] == 3
        assert live['maximum_stack_bytes'] == old['maximum_stack_bytes'] == stack
        assert live['faults'] == proto['faults'] == old['faults']
        for value in (live, faults):
            assert value['streamed_foreground_results_observed'] and value['private_foreground_arena_ABI'] == 214
            assert not value['original_full_foreground_table_produced']
            assert value['foreground_and_semantic_rows_equal_verified_original_C']
            assert value['all_SPI_commands_exact'] and value['old_front_and_all_source_pixels_unchanged']
            assert value['actual_atomic_publication_executed'] and not value['oracle_foreground_supplied_to_AVR']
            assert not value['actual_new_raster_replayed'] and not value['new_original_ROM_execution']
            assert not value['whole_bout_pacing_verified'] and not value['field469_verified']
        indexed = [{key(f): f for f in value['fields']} for value in (proto, old)]
        changes = []
        for field in live['fields']:
            baselines = [index[key(field)] for index in indexed]
            for baseline in baselines:
                same = ('semantic_sha256', 'command_sha256', 'payload_writes', 'payload_reads', 'metadata_payload_reads')
                assert all(field[k] == baseline[k] for k in same)
                assert len(field['reuse']) == len(baseline['reuse'])
            updates = [{row['label']: row for row in f['reuse']} for f in baselines]
            for row in field['reuse']:
                before, selected = [rows[row['label']] for rows in updates]
                same = ('mode', 'dirty_rows', 'payload_writes', 'payload_reads', 'command_writes', 'command_sha256')
                assert all(row[k] == baseline[k] for baseline in (before, selected) for k in same)
                assert sum(row['instruction_profile'].values()) == row['prepare_clocks']
                count = row['actual_streamed_foreground_rows']
                assert count == (0 if row['mode'] == 2 else 144 if row['command_writes'] == 1520 else row['dirty_rows'])
                saved = before['prepare_clocks'] - row['prepare_clocks']
                selected_saved = selected['prepare_clocks'] - row['prepare_clocks']
                assert (saved == selected_saved == 0) if row['mode'] == 2 else saved > 0
                changes.append(dict(match=field['match'], snapshot=field['snapshot'], buffer=field['buffer'], wide=field['wide'],
                                    label=row['label'], mode=row['mode'], dirty_rows=row['dirty_rows'],
                                    actual_streamed_foreground_rows=count, v126=before['prepare_clocks'],
                                    v125=selected['prepare_clocks'], current=row['prepare_clocks'],
                                    saved_vs_v126=saved, saved_vs_v125=selected_saved))
        assert len(faults['fields']) == 1 and faults['fields'][0]['snapshot_file'] == 'm11-pressure.snapshots.z'
        assert faults['fields'][0]['snapshot'] == 0
        for site in ('group-ready', 'fullkey-copy', 'row-ready'):
            for event in ('epoch', 'close', 'owner'):
                assert faults['faults']['streaming-' + site + '-' + event] == 1
        assert faults['faults']['streaming-fresh-cold-recovery'] == 9
        assert faults['faults']['delta-tail-preflight-rejection'] == 4
        recoveries = [r for r in faults['fields'][0]['reuse'] if r['label'].startswith('streaming-recovery-')]
        assert len(recoveries) == 9
        assert all(r['mode'] == 1 and r['command_writes'] == 1520 and r['actual_streamed_foreground_rows'] == 144 for r in recoveries)
        sandman = [r for r in changes if r['match'] == 11 and r['dirty_rows'] == 32]
        assert sandman and all(r['saved_vs_v125'] > 0 and r['current'] > 124439 for r in sandman)
        cold = [r for r in changes if r['label'] == 'cold']
        assert cold and all(r['saved_vs_v125'] < 0 for r in cold)
        canonical = [r for r in changes if not r['label'].startswith('sparse-fault-recovery-')]
        assert len(canonical) == (42 if cc == 'avr' else 168)
        comparisons.append(dict(compiler=cc, component_flash=flash, v125_component_flash=oldbuild['allocated_flash_bytes'],
                                component_static_data=58, component_live_stack=stack, actual_unit_cases=1722,
                                live_base_fields=fields, canonical_preparations=len(canonical),
                                targeted_streaming_faults=9, fresh_cold_recoveries=9,
                                changed_preparation_saved_vs_v126=bounds([r['saved_vs_v126'] for r in changes if r['mode'] != 2]),
                                changed_preparation_saved_vs_v125=bounds([r['saved_vs_v125'] for r in changes if r['mode'] != 2]),
                                cold_saved_vs_v125=bounds([r['saved_vs_v125'] for r in cold]),
                                Sandman32_saved_vs_v125=bounds([r['saved_vs_v125'] for r in sandman]),
                                Sandman32_clocks=bounds([r['current'] for r in sandman]),
                                highest_component_load_end=max(s['load_address'] + s['bytes'] for s in build['sections']),
                                clock_ranges=unit['clock_ranges'], unit_stack_bytes=unit['actual_stack_bytes'], comparison=changes))
    assert len(set(digests)) == 1
    assert digests[0] == '67c78494d772e3ea2fb09d7ca3bb58ac0fd05ab2779ccc3b74aaaddb6a66b5e2'
    for path in (Path(__file__), ROOT / 'src/NativeStreamingCoordinator.s',
                 ROOT / 'tools/generate_native_streaming_asm_v127.py', ROOT / 'tools/build_native_streaming_asm_v127.py',
                 ROOT / 'tools/test_native_streaming_asm_v127.py', ROOT / 'docs/native_streaming_asm_v127.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True, component_only=True, prototype_only=True, production_selected=False,
                  goal_complete=False, ship_eligible=False, new_release=False, previous_goal_turn='progress',
                  previous_checkpoint='native-streaming-verification-v126.json', private_foreground_arena_ABI=214,
                  foreground_coordinator_and_full_key_handoff_in_ASM=True, initialization_validation_still_in_C=True,
                  direct_cases_per_compiler=1722, unit_vector_lookup_is_logged_mock=True,
                  unit_mapper_selector_normalizer_actual_AVR=True, direct_unit_all_measured_categories_faster_than_C=True,
                  actual_streaming_results_compared_with_original_C_per_preparation=True,
                  actual_full_producer_and_kernel_SPI_executed_in_model=True, original_C_rows_and_SPI_commands_exact=True,
                  logical_streaming_faults_per_compiler=9, fresh_epoch_cold_recovery_per_compiler=9,
                  static_SRAM_added=0, caller_SRAM_added=0, SPI_bytes_added=0,
                  every_measured_changed_preparation_faster_than_v126_C=True,
                  performance_against_v125_mixed=True, covered_cold_preparations_slower_than_v125=True,
                  v125_performance_backend_remains_selected=True, packed_v122_maps_remain_separate=True,
                  full_application_graphics_renderer_audio_kernel_fit_verified=False,
                  complete_actual_raster_pixels_verified=False, physical_preempting_ISR_executed=False,
                  full_preparation_deadline_verified=False, current_field469_and_whole_bout_verified=False,
                  perfect_1_to_1_Mac_mechanics_verified=False, new_original_ROM_execution=False,
                  single_padded_UZE_dependency_requirement_preserved=True, comparison=comparisons,
                  release_sha256=release, unit_result_sha256=digests[0], source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS checked ASM streaming checkpoint:', len(bindings), 'bindings;',
          'exact C/ASM state and original FG/commands; mixed v125 timing; full goal INCOMPLETE', flush=True)


if __name__ == '__main__':
    main()
