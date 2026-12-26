#!/usr/bin/env python3
"""Bind private32-byte key reads, original query semantics and field results."""
import hashlib
import json
from pathlib import Path
from generate_native_fg_coalesced_v132 import matcher
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-fg-coalesced-verification-v132.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n')
    bindings = {}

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

    previous = report(ROOT / 'build/native-fg-query-verification-v131.json')
    assert not previous['ship_eligible'] and not previous['goal_complete']
    expected_counts = {'captured': 188, 'key-fuzz': 512, 'all-key-lengths': 122,
                       'bucket-collision': 61, 'end-region-fallback': 61,
                       'key-length-guard': 7, 'index-guard': 8,
                       'null-argument': 3, 'SPI-epoch-interruption': 12}
    key = lambda f: tuple(f[k] for k in ('family', 'match', 'snapshot_file', 'snapshot', 'tired', 'buffer', 'wide'))
    bounds = lambda values: [min(values), max(values)]
    comparisons, digests = [], []
    for cc, nfields, flash, stack in (('avr', 5, 62218, 409), ('gcc16', 20, 61648, 452)):
        folder = ROOT / f'build/native-fg-coalesced-{cc}-v132'
        build = report(folder / 'validation.json')
        unit = report(ROOT / f'build/native-fg-coalesced-unit-{cc}-v132/validation.json')
        live = report(ROOT / f'build/native-fg-coalesced-live-{cc}-v132/validation.json')
        faults = report(ROOT / f'build/native-fg-coalesced-faults-{cc}-v132/validation.json')
        oldbuild = report(ROOT / f'build/native-event-groups-{cc}-v130/validation.json')
        old = report(ROOT / f'build/native-event-groups-live-{cc}-v130/validation.json')
        earlier = report(ROOT / f'build/native-prepared-key-live-{cc}-v125/validation.json')
        assert build['private_coalesced_foreground_matcher_in_ASM'] and not build['production_selected']
        assert build['matcher_scratch_offset'] == 349 and build['matcher_scratch_bytes'] == 34
        assert build['matcher_maximum_read'] == 32 and build['matcher_stack_local_bytes'] == 0
        assert build['private_foreground_arena_ABI'] == 214 and build['foreground_state_bytes'] == 349
        assert build['foreground_arena_allocation'] == 432 and 349 + 34 == 383 <= 432
        assert build['allocated_flash_bytes'] == flash
        assert build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping']
        assert not build['packed_v122_maps_integrated'] and not build['complete_application_fit_verified']
        assert next(s['bytes'] for s in build['sections'] if s['name'] == '.data') == 58
        assert bind(folder / 'NativeForegroundStreamFind.s').decode() == matcher(bind(folder / 'NativeForegroundVectorFind.s').decode())
        before = bind(folder / 'NativeStreamingGroupedCoordinator.s').decode()
        assert before.count(' call PO_NativeForegroundVector_Find\n') == 1
        assert bind(folder / 'NativeStreamingCoalescedCoordinator.s').decode() == before.replace(
            ' call PO_NativeForegroundVector_Find\n', ' call PO_NativeForegroundStream_Find\n')
        _, symbols = load(folder / 'renderer.elf')
        assert 'PO_NativeForegroundStream_Find' in symbols and 'PO_NativeForegroundVector_Find' not in symbols
        assert all(n in symbols for n in ('PO_NativeForegroundFixed_Finish', 'PO_NativeForegroundFixed_Decode',
                                         'PO_NativeStreamingForeground_RowAdmitted', 'PO_NativeStreamingForeground_RowReady'))
        assert not unit['smoke_only'] and unit['cases'] == 974 and unit['counts'] == expected_counts
        assert unit['actual_original_and_coalesced_AVR_and_kernel_SPI']
        assert unit['exact_returns_index_state_outputs_and_private_arena_metadata']
        assert unit['only_new_scratch349_to382_may_differ'] and unit['SPI_read_boundaries_and_counts_may_change']
        assert unit['source_images_unchanged_and_no_SPI_writes']
        assert unit['caller_ABI_zero_register_stack_and_bounds_verified']
        assert unit['captured_unique_queries'] == 188
        assert unit['maximum_stack_bytes'] == {'PO_NativeForegroundVector_Find': 79, 'PO_NativeForegroundStream_Find': 79}
        assert all(t['saved'] > 0 for t in unit['clocks'] if t['kind'] == 'captured')
        digests.append(unit['result_sha256'])
        assert len(live['fields']) == nfields and live['profiles'] == 3
        assert live['maximum_stack_bytes'] == old['maximum_stack_bytes'] == stack
        assert live['faults'] == old['faults'] == earlier['faults']
        for value in (live, faults):
            for claim in ('streamed_foreground_results_observed', 'foreground_and_semantic_rows_equal_verified_original_C',
                          'all_SPI_commands_exact', 'old_front_and_all_source_pixels_unchanged', 'actual_atomic_publication_executed'):
                assert value[claim]
            for claim in ('original_full_foreground_table_produced', 'oracle_foreground_supplied_to_AVR',
                          'actual_new_raster_replayed', 'new_original_ROM_execution', 'whole_bout_pacing_verified', 'field469_verified'):
                assert not value[claim]
        indexes = [{key(f): f for f in value['fields']} for value in (old, earlier)]
        changes, read_changes = [], []
        for field in live['fields']:
            baselines = [i[key(field)] for i in indexes]
            for prior in baselines:
                assert all(field[k] == prior[k] for k in ('semantic_sha256', 'command_sha256', 'payload_writes'))
                assert len(field['reuse']) == len(prior['reuse'])
            updates = [{r['label']: r for r in f['reuse']} for f in baselines]
            for row in field['reuse']:
                prior, older = [u[row['label']] for u in updates]
                for baseline in (prior, older):
                    assert all(row[k] == baseline[k] for k in ('mode', 'dirty_rows', 'payload_writes', 'command_writes', 'command_sha256'))
                assert sum(row['instruction_profile'].values()) == row['prepare_clocks']
                count = row['actual_streamed_foreground_rows']
                assert count == (0 if row['mode'] == 2 else 144 if row['command_writes'] == 1520 else row['dirty_rows'])
                saved, saved125 = prior['prepare_clocks'] - row['prepare_clocks'], older['prepare_clocks'] - row['prepare_clocks']
                reads = row['payload_reads'] - prior['payload_reads']
                if row['mode'] == 2:assert saved == saved125 == reads == 0
                else:assert saved > 0
                read_changes.append(reads)
                changes.append(dict(match=field['match'], snapshot=field['snapshot'], buffer=field['buffer'], wide=field['wide'],
                                    label=row['label'], mode=row['mode'], dirty_rows=row['dirty_rows'],
                                    current=row['prepare_clocks'], saved_vs_v130=saved, saved_vs_v125=saved125,
                                    read_byte_change_vs_v130=reads, actual_streamed_foreground_rows=count))
        canonical = [r for r in changes if not r['label'].startswith('sparse-fault-recovery-')]
        assert len(canonical) == (42 if cc == 'avr' else 168)
        sandman = [r for r in changes if r['match'] == 11 and r['dirty_rows'] == 32]
        assert len(sandman) == (3 if cc == 'avr' else 12) and all(r['current'] > 124439 for r in sandman)
        assert len(faults['fields']) == 1 and faults['fields'][0]['snapshot_file'] == 'm11-pressure.snapshots.z'
        for site in ('coalesced-entry', 'coalesced-key-chunk', 'coalesced-finish'):
            for event in ('epoch', 'close', 'owner'):
                assert faults['faults']['streaming-' + site + '-' + event] == 1
        assert faults['faults']['streaming-fresh-cold-recovery'] == 9
        recoveries = [r for r in faults['fields'][0]['reuse'] if r['label'].startswith('streaming-recovery-')]
        assert len(recoveries) == 9
        assert all(r['mode'] == 1 and r['command_writes'] == 1520 and r['actual_streamed_foreground_rows'] == 144 for r in recoveries)
        comparisons.append(dict(compiler=cc, component_flash=flash, flash_saved=oldbuild['allocated_flash_bytes'] - flash,
                                component_static_data=58, component_live_stack=stack, unit_cases=974,
                                unit_captured_saved=bounds([t['saved'] for t in unit['clocks'] if t['kind'] == 'captured']),
                                base_fields=nfields, canonical_preparations=len(canonical), targeted_faults=9, fresh_cold_recoveries=9,
                                changed_saved_vs_v130=bounds([r['saved_vs_v130'] for r in changes if r['mode'] != 2]),
                                changed_saved_vs_v125=bounds([r['saved_vs_v125'] for r in changes if r['mode'] != 2]),
                                read_byte_changes_vs_v130=bounds(read_changes),
                                Sandman32_clocks=bounds([r['current'] for r in sandman]),
                                Sandman32_saved_vs_v130=bounds([r['saved_vs_v130'] for r in sandman]),
                                best_Sandman_gap=min(r['current'] for r in sandman) - 124439,
                                highest_component_load_end=max(s['load_address'] + s['bytes'] for s in build['sections']),
                                comparison=changes))
    assert len(set(digests)) == 1 and digests[0] == '904a903a9310bc7255a99f8844d5df054cea27db62e27297fd8e6e19daddf24c'
    for path in (Path(__file__), ROOT / 'tools/generate_native_fg_coalesced_v132.py', ROOT / 'tools/build_native_fg_coalesced_v132.py',
                 ROOT / 'tools/test_native_fg_coalesced_v132.py', ROOT / 'tools/test_native_fg_coalesced_faults_v132.py',
                 ROOT / 'docs/native_fg_coalesced_v132.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True, previous_goal_turn='progress', component_only=True, prototype_only=True,
                  production_selected=False, goal_complete=False, ship_eligible=False, new_release=False,
                  private_coalesced_matcher_in_ASM=True, all_prior_key_and_index_validation_retained=True,
                  header_length_checked_before_key_read=True, owned_arena_scratch_offset=349,
                  owned_arena_scratch_bytes=34, foreground_arena_peak_bytes_used=383, foreground_arena_allocation=432,
                  matcher_local_stack_bytes_removed=20, static_SRAM_added=0, caller_SRAM_added=0, SPI_allocation_added=0,
                  no_persistent_cache_or_asset_format_change=True, SPI_read_boundaries_and_counts_changed=True,
                  exact_original_return_index_output_and_private_metadata_verified=True,
                  actual_AVR_and_kernel_SPI_executed_in_model=True, original_C_foreground_and_command_results_exact=True,
                  whole_application_fit_verified=False, complete_actual_raster_pixels_verified=False,
                  full_preparation_deadline_verified=False, physical_preempting_ISR_executed=False,
                  current_field469_and_whole_bout_verified=False, perfect_1_to_1_Mac_mechanics_verified=False,
                  new_original_ROM_execution=False, single_padded_UZE_dependency_requirement_preserved=True,
                  comparison=comparisons, unit_semantic_sha256=digests[0], release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS coalesced foreground checkpoint:', len(bindings), 'bindings;974 cases/compiler;',
          'exact original fields/commands and9 targeted faults/compiler; full goal INCOMPLETE', flush=True)


if __name__ == '__main__':
    main()
