#!/usr/bin/env python3
"""Bind combined ASM metadata pass, full-field equality and fault recovery."""
import hashlib
import json
from pathlib import Path
from generate_native_event_groups_v130 import mapper
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-event-groups-verification-v130.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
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
        for path, digest in value['source_bindings'].items():
            if path in bindings:assert bindings[path] == digest, path
            else:bind(path, digest)
        return value

    previous = report(ROOT / 'build/native-mapper-borrow-verification-v129.json')
    assert not previous['ship_eligible'] and not previous['goal_complete']

    def key(field):
        return tuple(field[k] for k in ('family', 'match', 'snapshot_file', 'snapshot', 'tired', 'buffer', 'wide'))

    def bounds(values):
        return [min(values), max(values)]

    comparisons = []
    for cc, nfields, flash, stack in (('avr', 5, 62300, 409), ('gcc16', 20, 61728, 452)):
        folder = ROOT / f'build/native-event-groups-{cc}-v130'
        build = report(folder / 'validation.json')
        unit = report(ROOT / f'build/native-event-groups-unit-{cc}-v130/validation.json')
        live = report(ROOT / f'build/native-event-groups-live-{cc}-v130/validation.json')
        faults = report(ROOT / f'build/native-event-groups-faults-{cc}-v130/validation.json')
        before = report(ROOT / f'build/native-streaming-admitted-live-{cc}-v128/validation.json')
        selected = report(ROOT / f'build/native-prepared-key-live-{cc}-v125/validation.json')
        assert build['combined_foreground_events_and_group_masks_in_ASM'] and not build['production_selected']
        assert build['allocated_flash_bytes'] == flash
        assert build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping']
        assert build['private_foreground_arena_ABI'] == 214 and build['foreground_state_bytes'] == 349
        assert build['foreground_arena_allocation'] == 432 and build['work_arena_pointer_offset'] == 18
        assert not build['original_full_foreground_table_produced'] and not build['packed_v122_maps_integrated']
        assert not build['complete_application_fit_verified']
        assert next(s['bytes'] for s in build['sections'] if s['name'] == '.data') == 58
        assert bind(folder / 'NativeEventGroups.inc').decode() == mapper(bind(folder / 'NativeFieldFusedEvents.inc').decode())
        _, symbols = load(folder / 'renderer.elf')
        for name in ('PO_NativeFieldBatch_Begin', 'PO_NativeFieldEvents_Copy', 'PO_NativeStreamingForeground_RowAdmitted',
                     'PO_NativeStreamingForeground_RowReady', 'PO_NativeImmutableReusedFight_Visit'):
            assert name in symbols
        assert not any(name in symbols for name in ('PO_NativeMapper_Dirty240', 'PO_NativeFieldBorrow_Begin', 'PO_NativeBackgroundPrepare'))
        assert not unit['smoke_only'] and unit['fields'] == unit['fused_event_fields'] == 1883
        assert unit['pattern_address_line_comparisons'] == 451920 and unit['actual_query_comparisons'] == 22510
        assert unit['foreground_key_comparisons'] == 11639 and unit['group_mask_comparisons'] == 33894
        assert unit['event_copies'] == 1894 and unit['event_copy_invalid'] == 11
        assert unit['foreground_invalid_cases'] == 19 and unit['invalid_cases'] == 21
        assert unit['background_IRQ_faults'] == 4 and unit['cache_version_cross_checks'] == 4
        assert unit['exact_background_callback_counts'] and unit['saturated_count_fields'] == 1883
        assert unit['same_pointer_epoch_reinitializations'] == 3 and unit['cache_version'] == 224
        assert unit['maximum_component_stack_bytes'] == 20 and unit['maximum_query_clocks'] == 84
        assert unit['workspace_bytes'] == unit['metadata_cache_offset'] == 432
        assert unit['new_static_SRAM_bytes'] == unit['new_SPI_bytes'] == 0
        assert unit['actual_AVR_and_physical_stack'] and unit['ABI_OAM_and_workspace_guards']
        assert len(live['fields']) == nfields and live['profiles'] == 3
        assert live['faults'] == before['faults'] == selected['faults']
        assert live['maximum_stack_bytes'] == before['maximum_stack_bytes'] == stack
        for value in (live, faults):
            for claim in ('streamed_foreground_results_observed', 'foreground_and_semantic_rows_equal_verified_original_C',
                          'all_SPI_commands_exact', 'old_front_and_all_source_pixels_unchanged', 'actual_atomic_publication_executed'):
                assert value[claim]
            assert not value['oracle_foreground_supplied_to_AVR'] and not value['original_full_foreground_table_produced']
            for claim in ('actual_new_raster_replayed', 'new_original_ROM_execution', 'whole_bout_pacing_verified', 'field469_verified'):
                assert not value[claim]
        indexes = [{key(f): f for f in value['fields']} for value in (before, selected)]
        changes = []
        for field in live['fields']:
            baselines = [index[key(field)] for index in indexes]
            for old in baselines:
                assert all(field[k] == old[k] for k in ('semantic_sha256', 'command_sha256', 'payload_writes', 'payload_reads', 'metadata_payload_reads'))
                assert len(field['reuse']) == len(old['reuse'])
            updates = [{r['label']: r for r in old['reuse']} for old in baselines]
            for row in field['reuse']:
                old, original = [u[row['label']] for u in updates]
                for baseline in (old, original):
                    assert all(row[k] == baseline[k] for k in ('mode', 'dirty_rows', 'payload_writes', 'payload_reads', 'command_writes', 'command_sha256'))
                assert sum(row['instruction_profile'].values()) == row['prepare_clocks']
                count = row['actual_streamed_foreground_rows']
                assert count == (0 if row['mode'] == 2 else 144 if row['command_writes'] == 1520 else row['dirty_rows'])
                saved = old['prepare_clocks'] - row['prepare_clocks']
                saved125 = original['prepare_clocks'] - row['prepare_clocks']
                assert (saved == saved125 == 0) if row['mode'] == 2 else saved > 0
                if field['match'] == 11 and row['dirty_rows'] == 32:
                    assert row['instruction_profile']['PO_NativeFieldBatch_Begin'] == 17697
                    assert old['instruction_profile']['PO_NativeFieldBatch_Begin'] == 19503
                changes.append(dict(match=field['match'], snapshot=field['snapshot'], buffer=field['buffer'], wide=field['wide'],
                                    label=row['label'], mode=row['mode'], dirty_rows=row['dirty_rows'],
                                    actual_streamed_foreground_rows=count, current=row['prepare_clocks'],
                                    saved_vs_v128=saved, saved_vs_v125=saved125))
        sandman = [r for r in changes if r['match'] == 11 and r['dirty_rows'] == 32]
        assert len(sandman) == (3 if cc == 'avr' else 12)
        assert all(r['saved_vs_v128'] == 1806 and r['current'] > 124439 for r in sandman)
        canonical = [r for r in changes if not r['label'].startswith('sparse-fault-recovery-')]
        assert len(canonical) == (42 if cc == 'avr' else 168)
        assert len(faults['fields']) == 1 and faults['fields'][0]['snapshot_file'] == 'm11-pressure.snapshots.z'
        for site in ('event-store', 'group-store', 'ready-landed', 'copy-store'):
            for event in ('epoch', 'close', 'owner'):
                assert faults['faults']['fused-' + site + '-' + event] == 1
        assert faults['faults']['fused-fresh-cold-recovery'] == 12
        recoveries = [r for r in faults['fields'][0]['reuse'] if r['label'].startswith('fused-recovery-')]
        assert len(recoveries) == 12
        assert all(r['mode'] == 1 and r['command_writes'] == 1520 and r['actual_streamed_foreground_rows'] == 144 for r in recoveries)
        comparisons.append(dict(compiler=cc, component_flash=flash, flash_added_vs_v128=30, static_data=58,
                                live_stack_bytes=stack, base_fields=nfields, canonical_preparations=len(canonical),
                                exact_latch_comparisons=451920, exact_foreground_keys=11639, exact_group_masks=33894,
                                targeted_faults=12, fresh_epoch_cold_recoveries=12,
                                changed_saved_vs_v128=bounds([r['saved_vs_v128'] for r in changes if r['mode'] != 2]),
                                changed_saved_vs_v125=bounds([r['saved_vs_v125'] for r in changes if r['mode'] != 2]),
                                Sandman32_clocks=bounds([r['current'] for r in sandman]),
                                Sandman32_saved_vs_v125=bounds([r['saved_vs_v125'] for r in sandman]),
                                best_Sandman32_gap=min(r['current'] for r in sandman) - 124439,
                                highest_component_load_end=max(s['load_address'] + s['bytes'] for s in build['sections']),
                                comparison=changes))
    for path in (Path(__file__), ROOT / 'tools/generate_native_event_groups_v130.py', ROOT / 'tools/build_native_event_groups_v130.py',
                 ROOT / 'tools/test_native_event_groups_v130.py', ROOT / 'tools/test_native_event_groups_faults_v130.py',
                 ROOT / 'docs/native_event_groups_v130.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True, previous_goal_turn='progress', component_only=True, prototype_only=True,
                  production_selected=False, goal_complete=False, ship_eligible=False, new_release=False,
                  foreground_events_and_groups_combined_in_ASM=True, original_full_mapper_calculation_unchanged=True,
                  rejected_v129_candidates_not_linked=True, actual_mapper_and_key_units_per_compiler=1883,
                  exact_latch_comparisons_per_compiler=451920, original_C_fields_and_SPI_commands_exact=True,
                  existing_model_fault_counters_preserved=True, changed_metadata_faults_per_compiler=12,
                  prior_v128_coordinator_fault_proofs_retained_without_rerun=True,
                  every_measured_changed_producer_preparation_faster_than_v128=True,
                  static_SRAM_added=0, caller_SRAM_added=0, SPI_bytes_added=0,
                  complete_game_graphics_renderer_audio_kernel_fit_verified=False,
                  full_preparation_deadline_verified=False, complete_actual_raster_pixels_verified=False,
                  physical_preempting_ISR_executed=False, current_field469_and_whole_bout_verified=False,
                  perfect_1_to_1_Mac_mechanics_verified=False, new_original_ROM_execution=False,
                  single_padded_UZE_dependency_requirement_preserved=True, comparison=comparisons,
                  release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS combined ASM event/group checkpoint:', len(bindings), 'bindings;',
          'exact original fields/commands; 12 metadata faults/compiler; full goal INCOMPLETE', flush=True)


if __name__ == '__main__':
    main()
