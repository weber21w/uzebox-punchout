#!/usr/bin/env python3
"""Bind fused event equivalence, cache-version rejection and real-SPI recovery."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-fused-events-verification-v124.json'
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

    previous = report(ROOT / 'build/native-group-payload-verification-v123.json')
    assert not previous['ship_eligible'] and not previous['goal_complete']
    comparisons, version_digests = [], []

    def key(field):
        return tuple(field[k] for k in ('family', 'match', 'snapshot_file', 'snapshot', 'tired', 'buffer', 'wide'))

    def bounds(values):
        return [min(values), max(values)]

    for cc, field_count, flash, stack in (('avr', 5, 62608, 409), ('gcc16', 20, 62032, 452)):
        build = report(ROOT / f'build/native-fused-events-renderer-{cc}-v124/validation.json')
        oldbuild = report(ROOT / f'build/native-group-payload-renderer-{cc}-v123/validation.json')
        unit = report(ROOT / f'build/native-fused-events-unit-{cc}-v124/validation.json')
        version = report(ROOT / f'build/native-fused-event-versions-{cc}-v124/validation.json')
        live = report(ROOT / f'build/native-fused-events-live-{cc}-v124/validation.json')
        old = report(ROOT / f'build/native-group-payload-live-{cc}-v123/validation.json')
        faults = report(ROOT / f'build/native-fused-events-faults-{cc}-v124/validation.json')
        assert build['fused_mapper_foreground_events'] and build['mapper_cache_version'] == 224
        assert build['event_scratch_offset'] == 120 and build['event_scratch_bytes'] == 18
        assert build['allocated_flash_bytes'] == flash
        assert build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping']
        assert not build['packed_v122_maps_integrated'] and not build['complete_application_fit_verified']
        assert next(s['bytes'] for s in build['sections'] if s['name'] == '.data') == 58
        assert unit['actual_AVR_and_physical_stack'] and unit['ABI_OAM_and_workspace_guards']
        assert not unit['smoke_only'] and unit['fused_event_fields'] == unit['saturated_count_fields'] == 1883
        assert unit['pattern_address_line_comparisons'] == 451920
        assert unit['foreground_key_comparisons'] == 11639 and unit['group_mask_comparisons'] == 33894
        assert unit['foreground_invalid_cases'] == 19 and unit['event_copy_invalid'] == 11
        assert unit['event_copies'] == 1894 and unit['cache_version'] == 224
        assert unit['background_IRQ_faults'] == 4 and unit['exact_background_callback_counts']
        assert unit['maximum_component_stack_bytes'] == 20
        assert unit['new_static_SRAM_bytes'] == unit['new_SPI_bytes'] == 0
        assert version['cases'] == 20 and version['actual_AVR'] and version['both_heights']
        assert version['old_and_new_builder_caches_executed']
        assert version['old_new_query_and_foreground_consumers_reject_mixed_versions']
        assert version['prepared_event_consumer_rejects_old_version'] and version['ABI_preserved']
        version_digests.append(version['result_sha256'])
        assert len(live['fields']) == field_count and live['profiles'] == 3
        assert live['maximum_stack_bytes'] == stack == old['maximum_stack_bytes']
        assert live['faults'] == old['faults']
        for value in (live, faults):
            assert value['foreground_and_semantic_rows_equal_verified_original_C']
            assert value['all_SPI_commands_exact'] and value['old_front_and_all_source_pixels_unchanged']
            assert value['actual_atomic_publication_executed'] and not value['oracle_foreground_supplied_to_AVR']
            assert not value['actual_new_raster_replayed'] and not value['new_original_ROM_execution']
            assert not value['whole_bout_pacing_verified'] and not value['field469_verified']
        old_fields = {key(field): field for field in old['fields']}
        changes, base_changes = [], []
        for field in live['fields']:
            baseline = old_fields[key(field)]
            same = ('payload_reads', 'payload_writes', 'metadata_payload_reads', 'semantic_sha256', 'command_sha256')
            assert tuple(field[k] for k in same) == tuple(baseline[k] for k in same)
            base_changes.append(baseline['prepare_clocks'] - field['prepare_clocks'])
            old_updates = {row['label']: row for row in baseline['reuse']}
            assert len(field['reuse']) == len(baseline['reuse'])
            for update in field['reuse']:
                prior = old_updates[update['label']]
                same = ('mode', 'dirty_rows', 'payload_reads', 'payload_writes', 'command_writes', 'command_sha256')
                assert tuple(update[k] for k in same) == tuple(prior[k] for k in same)
                assert sum(update['instruction_profile'].values()) == update['prepare_clocks']
                saved = prior['prepare_clocks'] - update['prepare_clocks']
                assert saved == 0 if update['mode'] == 2 else saved > 0
                changes.append(dict(match=field['match'], snapshot=field['snapshot'], buffer=field['buffer'], wide=field['wide'],
                                    label=update['label'], mode=update['mode'], dirty_rows=update['dirty_rows'],
                                    previous=prior['prepare_clocks'], current=update['prepare_clocks'], saved_clocks=saved))
        assert len(faults['fields']) == 1 and faults['fields'][0]['snapshot'] == 0
        assert faults['fields'][0]['snapshot_file'] == 'm11-pressure.snapshots.z'
        for site in ('event-store', 'ready-landed', 'copy-store'):
            for event in ('epoch', 'close', 'owner'):
                assert faults['faults']['fused-' + site + '-' + event] == 1
        assert faults['faults']['fused-fresh-cold-recovery'] == 9
        recoveries = [row for row in faults['fields'][0]['reuse'] if row['label'].startswith('fused-recovery-')]
        assert len(recoveries) == 9 and all(row['mode'] == 1 and row['command_writes'] == 1520 for row in recoveries)
        sandman = [row for row in changes if row['match'] == 11 and row['dirty_rows'] == 32]
        assert sandman and all(row['saved_clocks'] == 3080 and row['current'] > 124439 for row in sandman)
        canonical = [row for row in changes if not row['label'].startswith('sparse-fault-recovery-')]
        assert len(canonical) == (42 if cc == 'avr' else 168)
        comparisons.append(dict(compiler=cc, previous_component_flash=oldbuild['allocated_flash_bytes'],
                                component_flash=flash, flash_bytes_added=flash - oldbuild['allocated_flash_bytes'],
                                component_static_data=58, component_live_stack=stack, unit_fields=1883,
                                live_base_fields=field_count, canonical_preparations=len(canonical),
                                targeted_event_faults=9, fresh_cold_recoveries=9,
                                all_measured_saved_clocks=bounds([row['saved_clocks'] for row in changes]),
                                changed_preparation_saved_clocks=bounds([row['saved_clocks'] for row in changes if row['mode'] != 2]),
                                base_preparation_saved_clocks=bounds(base_changes), Sandman32_clocks=bounds([row['current'] for row in sandman]),
                                highest_component_load_end=max(s['load_address'] + s['bytes'] for s in build['sections']),
                                actual_application_not_packageable=True, comparison=changes))
    assert len(set(version_digests)) == 1
    for path in (Path(__file__), ROOT / 'src/NativeFieldEventsCopy.s',
                 ROOT / 'tools/generate_native_fused_events_v124.py', ROOT / 'tools/build_native_fused_events_renderer_v124.py',
                 ROOT / 'tools/test_native_fused_events_v124.py', ROOT / 'tools/test_native_fused_events_renderer_v124.py',
                 ROOT / 'tools/test_native_fused_event_faults_v124.py', ROOT / 'tools/test_native_fused_event_versions_v124.py',
                 ROOT / 'docs/native_fused_events_v124.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True, component_only=True, goal_complete=False, ship_eligible=False, new_release=False,
                  previous_goal_turn='progress', previous_checkpoint='native-group-payload-verification-v123.json',
                  fused_mapper_and_foreground_event_scan_in_ASM=True, event_cache_version=224,
                  exact_event_fields_per_compiler=1883, all_240_latches_and_first_eight_preserved=True,
                  mixed_version_rejection_combinations_per_compiler=20,
                  actual_full_producer_and_kernel_SPI_executed=True,
                  original_C_semantic_rows_and_SPI_commands_exact=True, SPI_byte_counts_exact=True,
                  full_path_SPI_read_order_changed=True, logical_event_faults_per_compiler=9,
                  fresh_epoch_cold_recovery_per_compiler=9, source_images_and_old_front_unchanged=True,
                  static_SRAM_added=0, caller_SRAM_added=0, SPI_bytes_added=0,
                  packed_v122_maps_remain_separate=True, comparison=comparisons,
                  full_application_graphics_renderer_audio_kernel_fit_verified=False,
                  complete_actual_raster_pixels_verified=False, physical_preempting_ISR_executed=False,
                  full_preparation_deadline_verified=False, current_field469_and_whole_bout_verified=False,
                  perfect_1_to_1_Mac_mechanics_verified=False, new_original_ROM_execution=False,
                  single_padded_UZE_dependency_requirement_preserved=True,
                  release_sha256=release, version_result_sha256=version_digests[0], source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS fused events checkpoint:', len(bindings), 'bindings;1883 unit fields/compiler;',
          'real producer and event IRQ recovery; full target/deadline INCOMPLETE', flush=True)


if __name__ == '__main__':
    main()
