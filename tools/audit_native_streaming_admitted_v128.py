#!/usr/bin/env python3
"""Bind admitted continuation ownership, original results and timing limits."""
import hashlib
import json
from pathlib import Path
from pose_avr_test_cpu import load
from generate_native_streaming_admitted_v128 import coordinator

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-streaming-admitted-verification-v128.json'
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

    previous = report(ROOT / 'build/native-streaming-asm-verification-v127.json')
    assert not previous['ship_eligible'] and not previous['goal_complete']
    comparisons, digests = [], []
    expected_counts = {'row-dense': 512, 'row-all-Y': 288, 'row-cached': 288,
                       'row-empty': 8, 'row-fuzz': 256, 'row-guard-or-fault': 28,
                       'row-long-nonempty-span': 1, 'key-all-bounded-lengths': 306,
                       'key-guard': 23, 'key-copy-interruption': 12,
                       'row-dense-admitted': 512, 'row-all-Y-admitted': 288,
                       'row-cached-admitted': 288, 'row-empty-admitted': 8,
                       'row-fuzz-admitted': 256, 'row-admitted-selected-guard': 17,
                       'row-admitted-store-interruption': 15}

    def key(field):
        return tuple(field[k] for k in ('family', 'match', 'snapshot_file', 'snapshot', 'tired', 'buffer', 'wide'))

    def bounds(values):
        return [min(values), max(values)]

    def streamed(value):
        assert value['streamed_foreground_results_observed'] and value['private_foreground_arena_ABI'] == 214
        assert not value['original_full_foreground_table_produced']
        assert value['foreground_and_semantic_rows_equal_verified_original_C']
        assert value['all_SPI_commands_exact'] and value['old_front_and_all_source_pixels_unchanged']
        assert value['actual_atomic_publication_executed'] and not value['oracle_foreground_supplied_to_AVR']
        for claim in ('actual_new_raster_replayed', 'new_original_ROM_execution', 'whole_bout_pacing_verified', 'field469_verified'):
            assert not value[claim]

    for cc, fields, flash, stack in (('avr', 5, 62270, 409), ('gcc16', 20, 61698, 452)):
        folder = ROOT / f'build/native-streaming-admitted-{cc}-v128'
        build = report(folder / 'validation.json')
        unit = report(ROOT / f'build/native-streaming-admitted-unit-{cc}-v128/validation.json')
        live = report(ROOT / f'build/native-streaming-admitted-live-{cc}-v128/validation.json')
        faults = report(ROOT / f'build/native-streaming-admitted-faults-{cc}-v128/validation.json')
        cached = report(ROOT / f'build/native-streaming-admitted-cached-faults-{cc}-v128/validation.json')
        proto = report(ROOT / f'build/native-streaming-asm-live-{cc}-v127/validation.json')
        old = report(ROOT / f'build/native-prepared-key-live-{cc}-v125/validation.json')
        assert build['private_admitted_row_continuation_in_ASM'] and build['checked_row_entry_retained']
        assert not build['production_selected'] and build['initialization_validation_still_in_C']
        assert build['private_foreground_arena_ABI'] == 214 and build['foreground_state_bytes'] == 349
        assert build['foreground_arena_allocation'] == 432 and build['work_arena_pointer_offset'] == 18
        assert not build['original_full_foreground_table_produced']
        assert build['allocated_flash_bytes'] == flash
        assert flash - next(v['component_flash'] for v in previous['comparison'] if v['compiler'] == cc) == 284
        assert build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping']
        assert not build['packed_v122_maps_integrated'] and not build['complete_application_fit_verified']
        assert next(s['bytes'] for s in build['sections'] if s['name'] == '.data') == 58
        _, symbols = load(folder / 'renderer.elf')
        for name in ('PO_NativeStreamingForeground_Init', 'PO_NativeStreamingForeground_Row',
                     'PO_NativeStreamingForeground_RowAdmitted', 'PO_NativeStreamingForeground_GroupAdmitted',
                     'PO_NativeStreamingForeground_RowReady', 'PO_NativeStreamingForeground_FullKey',
                     'PO_NativeImmutableReusedFight_Visit'):
            assert name in symbols, name
        assert symbols['PO_NativeStreamingForeground_Row'] < symbols['PO_NativeStreamingForeground_GroupAdmitted'] < symbols['PO_NativeStreamingForeground_RowReady']
        assert bind(folder / 'NativeStreamingGroupedCoordinator.s').decode() == coordinator(bind(ROOT / 'src/NativeStreamingCoordinator.s').decode())
        original = ROOT / f'build/native-streaming-asm-{cc}-v127'
        for name in ('FullFight.c', 'SnapshotVisit.s'):
            before = bind(original / ('NativeStreaming' + name)).decode()
            expected = before.replace('PO_NativeStreamingForeground_Row', 'PO_NativeStreamingForeground_RowAdmitted')
            if name.endswith('.c'):
                expected = ('#include "NativeStreamingForeground.h"\n'
                            'extern u8 PO_NativeStreamingForeground_RowAdmitted(PO_NativeImmutableStream*,u8,PO_NativeDirectRow*);\n' + expected)
            assert bind(folder / ('NativeStreamingAdmitted' + name)).decode() == expected
        assert not unit['smoke_only'] and unit['actual_AVR'] and unit['cases'] == 3106
        assert unit['counts'] == expected_counts and sum(expected_counts.values()) == 3106
        assert unit['private_admitted_row_continuation_executed']
        assert unit['private_continuation_requires_validated_immutable_field']
        assert unit['public_argument_cache_and_source_guards_retained']
        assert unit['private_row_store_epoch_owner_window_faults'] == 15
        assert unit['vector_lookup_is_logged_mock'] and not unit['actual_kernel_SPI_executed']
        assert unit['mapper_full_selector_and_normalizer_execute_actual_AVR']
        assert unit['exact_C_return_state_outputs_ordered_keys_and_helper_calls']
        assert unit['source_OAM_job_and_caller_ABI_preserved']
        for name in ('row-dense', 'row-all-Y', 'row-empty', 'row-fuzz'):
            checked, admitted = [unit['clock_ranges'][name + suffix] for suffix in ('', '-admitted')]
            assert checked['ASM_min'] - admitted['ASM_min'] == checked['ASM_max'] - admitted['ASM_max'] == 42
        for name, cost in (('row-cached', 224), ('row-cached-admitted', 151)):
            assert unit['clock_ranges'][name]['ASM_min'] == unit['clock_ranges'][name]['ASM_max'] == cost
        assert unit['actual_stack_bytes']['PO_NativeStreamingForeground_RowAdmitted'] == 28
        assert unit['actual_stack_bytes']['PO_NativeStreamingForeground_FullKey'] == 12
        digests.append(unit['result_sha256'])
        assert len(live['fields']) == fields and live['profiles'] == 3
        assert live['maximum_stack_bytes'] == proto['maximum_stack_bytes'] == stack
        assert live['faults'] == proto['faults'] == old['faults']
        for value in (live, faults, cached):
            streamed(value)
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
                                    actual_streamed_foreground_rows=count, v127=before['prepare_clocks'],
                                    v125=selected['prepare_clocks'], current=row['prepare_clocks'],
                                    saved_vs_v127=saved, saved_vs_v125=selected_saved))
        for value, sites in ((faults, ('group-ready', 'fullkey-copy', 'row-ready')), (cached, ('admitted-row-store',))):
            assert len(value['fields']) == 1 and value['fields'][0]['snapshot_file'] == 'm11-pressure.snapshots.z'
            assert value['fields'][0]['snapshot'] == 0
            for site in sites:
                for event in ('epoch', 'close', 'owner'):
                    assert value['faults']['streaming-' + site + '-' + event] == 1
            total = len(sites) * 3
            assert value['faults']['streaming-fresh-cold-recovery'] == total
            recoveries = [r for r in value['fields'][0]['reuse'] if r['label'].startswith('streaming-recovery-')]
            assert len(recoveries) == total
            assert all(r['mode'] == 1 and r['command_writes'] == 1520 and r['actual_streamed_foreground_rows'] == 144 for r in recoveries)
        nonstream = lambda value: {k: v for k, v in value['faults'].items() if not k.startswith('streaming-')}
        assert nonstream(faults) == nonstream(cached)
        sandman = [r for r in changes if r['match'] == 11 and r['dirty_rows'] == 32]
        assert sandman and all(r['saved_vs_v125'] > 0 and r['current'] > 124439 for r in sandman)
        canonical = [r for r in changes if not r['label'].startswith('sparse-fault-recovery-')]
        assert len(canonical) == (42 if cc == 'avr' else 168)
        assert min(r['saved_vs_v125'] for r in changes) < 0 < max(r['saved_vs_v125'] for r in changes)
        comparisons.append(dict(compiler=cc, component_flash=flash, flash_added_vs_v127=284,
                                component_static_data=58, component_live_stack=stack, actual_unit_cases=3106,
                                live_base_fields=fields, canonical_preparations=len(canonical),
                                targeted_streaming_faults=12, fresh_cold_recoveries=12,
                                changed_preparation_saved_vs_v127=bounds([r['saved_vs_v127'] for r in changes if r['mode'] != 2]),
                                changed_preparation_saved_vs_v125=bounds([r['saved_vs_v125'] for r in changes if r['mode'] != 2]),
                                cold_saved_vs_v125=bounds([r['saved_vs_v125'] for r in changes if r['label'] == 'cold']),
                                Sandman32_saved_vs_v125=bounds([r['saved_vs_v125'] for r in sandman]),
                                Sandman32_clocks=bounds([r['current'] for r in sandman]),
                                best_Sandman32_gap_over_component_window=min(r['current'] for r in sandman) - 124439,
                                highest_component_load_end=max(s['load_address'] + s['bytes'] for s in build['sections']),
                                unit_stack_bytes=unit['actual_stack_bytes'], comparison=changes))
    assert len(set(digests)) == 1 and digests[0] == '1180fe9bceb59e6ff3e86e04f4131045d158836281f6eb1490fcb9e7a1c959e8'
    for path in (Path(__file__), ROOT / 'src/NativeStreamingAdmittedRow.s',
                 ROOT / 'tools/generate_native_streaming_admitted_v128.py', ROOT / 'tools/build_native_streaming_admitted_v128.py',
                 ROOT / 'tools/test_native_streaming_admitted_v128.py', ROOT / 'tools/test_native_streaming_admitted_faults_v128.py',
                 ROOT / 'docs/native_streaming_admitted_v128.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True, component_only=True, prototype_only=True, production_selected=False,
                  goal_complete=False, ship_eligible=False, new_release=False, previous_goal_turn='progress',
                  previous_checkpoint='native-streaming-asm-verification-v127.json', private_foreground_arena_ABI=214,
                  private_admitted_continuation_in_ASM=True, checked_public_entry_retained=True,
                  private_pointer_ownership_established_by_full_and_partial_field_validation=True,
                  private_late_failure_may_change_only_unpublished_staging=True,
                  direct_cases_per_compiler=3106, retained_v127_cases=1722, new_admitted_cases=1384,
                  unit_vector_lookup_is_logged_mock=True, unit_mapper_selector_normalizer_actual_AVR=True,
                  actual_streaming_results_compared_with_original_C_per_preparation=True,
                  actual_full_producer_and_kernel_SPI_executed_in_model=True,
                  original_C_rows_and_SPI_commands_exact=True, cached_row_write_faults_per_compiler=3,
                  total_targeted_streaming_faults_per_compiler=12, fresh_epoch_cold_recoveries_per_compiler=12,
                  static_SRAM_added=0, caller_SRAM_added=0, SPI_bytes_added=0,
                  every_measured_changed_preparation_faster_than_v127=True,
                  performance_against_v125_mixed=True, packed_v122_maps_remain_separate=True,
                  full_application_graphics_renderer_audio_kernel_fit_verified=False,
                  complete_actual_raster_pixels_verified=False, physical_preempting_ISR_executed=False,
                  full_preparation_deadline_verified=False, current_field469_and_whole_bout_verified=False,
                  perfect_1_to_1_Mac_mechanics_verified=False, new_original_ROM_execution=False,
                  single_padded_UZE_dependency_requirement_preserved=True, comparison=comparisons,
                  release_sha256=release, unit_result_sha256=digests[0], source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS admitted ASM streaming checkpoint:', len(bindings), 'bindings;',
          '3106 unit cases/compiler, exact original FG/commands, 12 targeted faults/compiler; full goal INCOMPLETE', flush=True)


if __name__ == '__main__':
    main()
