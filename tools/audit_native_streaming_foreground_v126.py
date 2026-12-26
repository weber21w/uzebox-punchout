#!/usr/bin/env python3
"""Bind the shared-key prototype, original-C result observations and slowdown."""
import hashlib
import json
from pathlib import Path
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-streaming-verification-v126.json'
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

    previous = report(ROOT / 'build/native-prepared-key-verification-v125.json')
    assert not previous['ship_eligible'] and not previous['goal_complete']
    comparisons, digests = [], []

    def key(field):
        return tuple(field[k] for k in ('family', 'match', 'snapshot_file', 'snapshot', 'tired', 'buffer', 'wide'))

    def bounds(values):
        return [min(values), max(values)]

    for cc, fields, flash in (('avr', 5, 61898), ('gcc16', 20, 61330)):
        build = report(ROOT / f'build/native-streaming-foreground-{cc}-v126/validation.json')
        oldbuild = report(ROOT / f'build/native-prepared-key-renderer-{cc}-v125/validation.json')
        unit = report(ROOT / f'build/native-streaming-normalize-{cc}-v126/validation.json')
        live = report(ROOT / f'build/native-streaming-broad-{cc}-v126/validation.json')
        old = report(ROOT / f'build/native-prepared-key-live-{cc}-v125/validation.json')
        faults = report(ROOT / f'build/native-streaming-faults-{cc}-v126/validation.json')
        assert build['streaming_foreground_prototype'] and not build['production_selected']
        assert build['private_foreground_arena_ABI'] == 214 and build['foreground_state_bytes'] == 349
        assert build['foreground_arena_allocation'] == 432 and build['work_arena_pointer_offset'] == 18
        assert build['shared_priority_aware_full_key'] and build['foreground_coordinator_still_in_C']
        assert not build['original_full_foreground_table_produced']
        assert build['allocated_flash_bytes'] == flash
        assert build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping']
        assert not build['packed_v122_maps_integrated'] and not build['complete_application_fit_verified']
        assert next(s['bytes'] for s in build['sections'] if s['name'] == '.data') == 58
        binary = ROOT / f'build/native-streaming-foreground-{cc}-v126/renderer.elf'
        bind(binary)
        _, symbols = load(binary)
        for name in ('PO_NativeStreamingForeground_Init', 'PO_NativeStreamingForeground_Row',
                     'PO_NativeStreamingForeground_RowReady', 'PO_NativeStreamingForeground_FullKey',
                     'PO_NativeStreamingForeground_Normalize', 'PO_NativeImmutableReusedFight_Visit'):
            assert name in symbols, name
        assert all(name not in symbols for name in ('PO_NativeForegroundSRAM_Fill', 'PO_NativeForegroundSRAM_Patch', 'PO_NativeForegroundPrepared_Key'))
        assert not unit['smoke_only'] and unit['actual_AVR'] and unit['cases'] == 2023
        assert unit['disjoint_full_and_compact_key_arenas'] and unit['full_key_bytes_preserved']
        assert unit['exact_old_AVR_and_independent_Python_keys'] and unit['OAM_events_and_mapper_cache_preserved']
        assert unit['physical_stack_and_caller_ABI_verified'] and unit['additional_cache_guards'] == 7
        assert unit['counters']['captured'] == 691 and unit['counters']['dense-all-attributes'] == 512
        assert unit['counters']['fuzz'] == 512 and unit['counters']['all-body-Y'] == 288
        assert unit['counters']['invalid-source'] == 18
        assert unit['new_static_SRAM_bytes'] == unit['new_SPI_bytes'] == 0
        digests.append(unit['result_sha256'])
        assert len(live['fields']) == fields and live['profiles'] == 3
        assert live['faults'] == old['faults']
        for value in (live, faults):
            assert value['streamed_foreground_results_observed'] and value['private_foreground_arena_ABI'] == 214
            assert not value['original_full_foreground_table_produced']
            assert value['foreground_and_semantic_rows_equal_verified_original_C']
            assert value['all_SPI_commands_exact'] and value['old_front_and_all_source_pixels_unchanged']
            assert value['actual_atomic_publication_executed'] and not value['oracle_foreground_supplied_to_AVR']
            assert not value['actual_new_raster_replayed'] and not value['new_original_ROM_execution']
            assert not value['whole_bout_pacing_verified'] and not value['field469_verified']
        old_fields = {key(field): field for field in old['fields']}
        changes, base_changes, read_changes = [], [], []
        for field in live['fields']:
            baseline = old_fields[key(field)]
            assert (field['semantic_sha256'], field['command_sha256']) == (baseline['semantic_sha256'], baseline['command_sha256'])
            assert field['payload_writes'] == baseline['payload_writes']
            assert field['payload_reads'] == baseline['payload_reads'] and field['metadata_payload_reads'] == baseline['metadata_payload_reads']
            base_changes.append(field['prepare_clocks'] - baseline['prepare_clocks'])
            read_changes.append(field['payload_reads'] - baseline['payload_reads'])
            old_updates = {row['label']: row for row in baseline['reuse']}
            assert len(field['reuse']) == len(baseline['reuse'])
            for update in field['reuse']:
                prior = old_updates[update['label']]
                same = ('mode', 'dirty_rows', 'payload_writes', 'command_writes', 'command_sha256')
                assert tuple(update[k] for k in same) == tuple(prior[k] for k in same)
                assert update['payload_reads'] == prior['payload_reads']
                assert sum(update['instruction_profile'].values()) == update['prepare_clocks']
                count = update['actual_streamed_foreground_rows']
                assert count == (0 if update['mode'] == 2 else 144 if update['command_writes'] == 1520 else update['dirty_rows'])
                added = update['prepare_clocks'] - prior['prepare_clocks']
                if update['mode'] == 2:
                    assert added == 0
                changes.append(dict(match=field['match'], snapshot=field['snapshot'], buffer=field['buffer'], wide=field['wide'],
                                    label=update['label'], mode=update['mode'], dirty_rows=update['dirty_rows'],
                                    actual_streamed_foreground_rows=count, previous=prior['prepare_clocks'], current=update['prepare_clocks'],
                                    extra_clocks=added, payload_read_change=update['payload_reads'] - prior['payload_reads']))
        assert len(faults['fields']) == 1 and faults['fields'][0]['snapshot'] == 0
        assert faults['fields'][0]['snapshot_file'] == 'm11-pressure.snapshots.z'
        for site in ('group-ready', 'fullkey-copy', 'row-ready'):
            for event in ('epoch', 'close', 'owner'):
                assert faults['faults']['streaming-' + site + '-' + event] == 1
        assert faults['faults']['streaming-fresh-cold-recovery'] == 9
        recoveries = [row for row in faults['fields'][0]['reuse'] if row['label'].startswith('streaming-recovery-')]
        assert len(recoveries) == 9 and all(row['mode'] == 1 and row['command_writes'] == 1520 and row['actual_streamed_foreground_rows'] == 144 for row in recoveries)
        sandman = [row for row in changes if row['match'] == 11 and row['dirty_rows'] == 32]
        assert sandman and all(row['extra_clocks'] > 0 and row['current'] > 124439 for row in sandman)
        canonical = [row for row in changes if not row['label'].startswith('sparse-fault-recovery-')]
        assert len(canonical) == (42 if cc == 'avr' else 168)
        comparisons.append(dict(compiler=cc, previous_component_flash=oldbuild['allocated_flash_bytes'], component_flash=flash,
                                flash_bytes_saved=oldbuild['allocated_flash_bytes'] - flash, component_static_data=58,
                                component_live_stack=live['maximum_stack_bytes'], previous_live_stack=old['maximum_stack_bytes'],
                                actual_key_cases=2023, live_base_fields=fields, canonical_preparations=len(canonical),
                                targeted_streaming_faults=9, fresh_cold_recoveries=9,
                                changed_preparation_extra_clocks=bounds([row['extra_clocks'] for row in changes if row['mode'] != 2]),
                                base_preparation_extra_clocks=bounds(base_changes), base_payload_read_changes=bounds(read_changes),
                                Sandman32_extra_clocks=bounds([row['extra_clocks'] for row in sandman]),
                                Sandman32_clocks=bounds([row['current'] for row in sandman]),
                                highest_component_load_end=max(s['load_address'] + s['bytes'] for s in build['sections']),
                                actual_application_not_packageable=True, comparison=changes))
    assert len(set(digests)) == 1
    for path in (Path(__file__), ROOT / 'src/NativeStreamingForeground.h', ROOT / 'src/NativeStreamingForeground.c',
                 ROOT / 'src/NativeStreamingForegroundRow.s', ROOT / 'tools/generate_native_streaming_foreground_v126.py',
                 ROOT / 'tools/build_native_streaming_foreground_v126.py', ROOT / 'tools/test_native_streaming_foreground_v126.py',
                 ROOT / 'tools/test_native_streaming_normalize_v126.py', ROOT / 'tools/test_native_streaming_faults_v126.py',
                 ROOT / 'docs/native_streaming_foreground_v126.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True, component_only=True, prototype_only=True, production_selected=False,
                  goal_complete=False, ship_eligible=False, new_release=False, previous_goal_turn='progress',
                  previous_checkpoint='native-prepared-key-verification-v125.json', private_foreground_arena_ABI=214,
                  foreground_full_key_shared_with_composition=True, original_full_foreground_table_produced=False,
                  actual_streaming_results_compared_with_original_C_per_preparation=True,
                  exact_key_cases_per_compiler=2023, retained_full_priority_keys_unchanged=True,
                  actual_full_producer_and_kernel_SPI_executed_in_model=True, original_C_rows_and_SPI_commands_exact=True,
                  SPI_transfer_byte_counts_exact=True, foreground_SPI_read_order_changed=True,
                  source_images_and_old_front_unchanged=True, logical_streaming_faults_per_compiler=9,
                  fresh_epoch_cold_recovery_per_compiler=9, static_SRAM_added=0, caller_SRAM_added=0, SPI_bytes_added=0,
                  foreground_coordinator_still_in_C=True, Sandman_timing_regresses=True,
                  v125_performance_backend_remains_selected=True, packed_v122_maps_remain_separate=True, comparison=comparisons,
                  full_application_graphics_renderer_audio_kernel_fit_verified=False,
                  complete_actual_raster_pixels_verified=False, physical_preempting_ISR_executed=False,
                  full_preparation_deadline_verified=False, current_field469_and_whole_bout_verified=False,
                  perfect_1_to_1_Mac_mechanics_verified=False, new_original_ROM_execution=False,
                  single_padded_UZE_dependency_requirement_preserved=True,
                  release_sha256=release, unit_result_sha256=digests[0], source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS streaming prototype checkpoint:', len(bindings), 'bindings; exact shared-key/FG semantics;',
          'C coordinator is slower and UNSELECTED; full target/deadline INCOMPLETE', flush=True)


if __name__ == '__main__':
    main()
