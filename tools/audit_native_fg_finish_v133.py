#!/usr/bin/env python3
"""Bind private ASM finish semantics, fault recovery and producer timing."""
import hashlib
import json
from pathlib import Path
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-fg-finish-verification-v133.json'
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

    previous = report(ROOT / 'build/native-fg-coalesced-verification-v132.json')
    assert not previous['ship_eligible'] and not previous['goal_complete']
    bounds = lambda values: [min(values), max(values)]
    identity = lambda f: tuple(f[k] for k in ('family', 'match', 'snapshot_file', 'snapshot', 'tired', 'buffer', 'wide'))
    comparisons, direct_digests, matcher_digests = [], [], []
    expected_direct = {'phase-placement-arena': 144, 'all-masks': 256, 'payload-fuzz': 512,
                       'decoder-state-guard': 16, 'decoder-key-guard': 6, 'vector-offset-guard': 10,
                       'physical-span-guard': 9, 'read-epoch-fault': 10, 'decode-epoch-fault': 4,
                       'invalid-decode-epoch-fault': 4}
    expected_matcher = {'captured': 188, 'key-fuzz': 512, 'all-key-lengths': 122,
                        'bucket-collision': 61, 'end-region-fallback': 61, 'key-length-guard': 7,
                        'index-guard': 8, 'null-argument': 3, 'SPI-epoch-interruption': 12}
    for cc, nfields, flash in (('avr', 5, 62236), ('gcc16', 20, 61666)):
        folder = ROOT / f'build/native-fg-finish-{cc}-v133'
        build = report(folder / 'validation.json')
        direct = report(ROOT / f'build/native-fg-finish-unit-{cc}-v133/validation.json')
        matcher = report(ROOT / f'build/native-fg-finish-matcher-{cc}-v133/validation.json')
        live = report(ROOT / f'build/native-fg-finish-live-{cc}-v133/validation.json')
        faults = report(ROOT / f'build/native-fg-finish-faults-{cc}-v133/validation.json')
        oldbuild = report(ROOT / f'build/native-fg-coalesced-{cc}-v132/validation.json')
        old = report(ROOT / f'build/native-fg-coalesced-live-{cc}-v132/validation.json')
        assert build['private_streaming_foreground_finish_in_ASM'] and build['generic_C_finish_unchanged']
        assert build['finish_scratch_offset'] == 349 and build['finish_scratch_bytes'] == 49
        assert build['foreground_arena_peak_bytes_used'] == 398 <= build['foreground_arena_allocation'] == 432
        assert build['foreground_state_bytes'] == 349 and build['private_foreground_arena_ABI'] == 214
        assert build['allocated_flash_bytes'] == flash == oldbuild['allocated_flash_bytes'] + 18
        assert next(s['bytes'] for s in build['sections'] if s['name'] == '.data') == 58
        assert build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping']
        assert not build['complete_application_fit_verified'] and not build['packed_v122_maps_integrated'] and not build['production_selected']
        original = bind(ROOT / f'build/native-fg-coalesced-{cc}-v132/NativeForegroundStreamFind.s').decode()
        assert original.count('jmp PO_NativeForegroundFixed_Finish') == 1
        assert bind(folder / 'NativeForegroundStreamFinishFind.s').decode() == original.replace(
            'jmp PO_NativeForegroundFixed_Finish', 'jmp PO_NativeForegroundStream_Finish')
        _, symbols = load(folder / 'renderer.elf')
        assert 'PO_NativeForegroundFixed_Finish' not in symbols and 'PO_NativeForegroundVector_Find' not in symbols
        assert all(n in symbols for n in ('PO_NativeForegroundStream_Find', 'PO_NativeForegroundStream_Finish',
            'PO_NativeForegroundFixed_Decode', 'PO_NativeForegroundVector_ReadChecked',
            'PO_NativeForegroundStream_Align25Begin', 'PO_NativeForegroundStream_Align25End',
            'PO_NativeStreamingForeground_RowReady', 'PO_NativeStreamingForeground_RowAdmitted'))
        assert direct['cases'] == 971 and direct['counts'] == expected_direct
        assert direct['exhaustive_linked_alignment_cases'] == 65536 and direct['alignment_clocks'] == [13]
        assert direct['alignment_sha256'] == '5dfbbdd5679fa6c7315ab693bd4171fe9b8402279d83390ddde3636388169428'
        assert direct['maximum_stack_bytes'] == {'PO_NativeForegroundFixed_Finish': 79, 'PO_NativeForegroundStream_Finish': 28}
        for claim in ('actual_linked_C_and_ASM_finish_and_kernel_SPI', 'exact_returns_index_live_arena_output_and_SPI_addresses',
                      'atomic_output_on_all_failures', 'all_injections_reached',
                      'physical_stack_ABI_zero_register_and_arena_bounds_verified', 'no_SPI_writes_or_source_mutations'):
            assert direct[claim]
        direct_digests.append(direct['result_sha256'])
        assert matcher['cases'] == 974 and matcher['counts'] == expected_matcher and not matcher['smoke_only']
        for claim in ('actual_v132_C_finish_and_v133_ASM_finish_AVR_and_kernel_SPI',
                      'exact_returns_index_state_outputs_and_private_arena_metadata',
                      'only_new_scratch349_to397_may_differ', 'source_images_unchanged_and_no_SPI_writes',
                      'caller_ABI_zero_register_stack_and_bounds_verified'):
            assert matcher[claim]
        assert all(r['original_reads'] == r['coalesced_reads'] for r in matcher['clocks'])
        assert all(r['saved'] > 0 for r in matcher['clocks'] if r['kind'] == 'captured')
        matcher_digests.append(matcher['result_sha256'])
        assert len(live['fields']) == nfields and live['profiles'] == 3 and live['faults'] == old['faults']
        assert live['maximum_stack_bytes'] <= old['maximum_stack_bytes']
        for value in (live, faults):
            for claim in ('streamed_foreground_results_observed', 'foreground_and_semantic_rows_equal_verified_original_C',
                          'all_SPI_commands_exact', 'old_front_and_all_source_pixels_unchanged', 'actual_atomic_publication_executed'):
                assert value[claim]
            for claim in ('actual_new_raster_replayed', 'new_original_ROM_execution', 'whole_bout_pacing_verified',
                          'field469_verified', 'original_full_foreground_table_produced', 'oracle_foreground_supplied_to_AVR'):
                assert not value[claim]
        prior_fields = {identity(f): f for f in old['fields']}
        changes = []
        for field in live['fields']:
            baseline = prior_fields[identity(field)]
            assert all(field[k] == baseline[k] for k in ('semantic_sha256', 'command_sha256', 'payload_reads', 'payload_writes'))
            prior_rows = {r['label']: r for r in baseline['reuse']}
            assert len(field['reuse']) == len(prior_rows)
            for row in field['reuse']:
                prior = prior_rows[row['label']]
                assert all(row[k] == prior[k] for k in ('mode', 'dirty_rows', 'payload_reads', 'payload_writes',
                                                       'command_writes', 'command_sha256', 'actual_streamed_foreground_rows'))
                assert sum(row['instruction_profile'].values()) == row['prepare_clocks']
                saved = prior['prepare_clocks'] - row['prepare_clocks']
                assert saved >= 0
                if row['mode'] == 2:assert saved == 0
                changes.append(dict(match=field['match'], snapshot=field['snapshot'], buffer=field['buffer'], wide=field['wide'],
                                    label=row['label'], mode=row['mode'], dirty_rows=row['dirty_rows'],
                                    current=row['prepare_clocks'], saved_vs_v132=saved))
        canonical = [r for r in changes if not r['label'].startswith('sparse-fault-recovery-')]
        assert len(canonical) == (42 if cc == 'avr' else 168)
        sandman = [r for r in changes if r['match'] == 11 and r['dirty_rows'] == 32]
        assert len(sandman) == (3 if cc == 'avr' else 12) and all(r['current'] > 124439 for r in sandman)
        assert len(faults['fields']) == 1 and faults['fields'][0]['snapshot_file'] == 'm11-pressure.snapshots.z'
        for site in ('finish-entry', 'finish-raw-byte', 'finish-temporary', 'finish-commit'):
            for event in ('epoch', 'close', 'owner'):assert faults['faults']['streaming-' + site + '-' + event] == 1
        assert faults['faults']['streaming-fresh-cold-recovery'] == 12
        recoveries = [r for r in faults['fields'][0]['reuse'] if r['label'].startswith('streaming-recovery-')]
        assert len(recoveries) == 12
        assert all(r['mode'] == 1 and r['command_writes'] == 1520 and r['actual_streamed_foreground_rows'] == 144 for r in recoveries)
        comparisons.append(dict(compiler=cc, component_flash=flash, flash_change_vs_v132=18, component_static_data=58,
                                component_live_stack=live['maximum_stack_bytes'], old_live_stack=old['maximum_stack_bytes'],
                                direct_finish_stack=28, old_direct_finish_stack=79,
                                direct_cases=971, matcher_cases=974, exhaustive_alignment_cases=65536,
                                captured_query_saved=bounds([r['saved'] for r in matcher['clocks'] if r['kind'] == 'captured']),
                                base_fields=nfields, canonical_preparations=len(canonical), targeted_faults=12, fresh_cold_recoveries=12,
                                changed_saved_vs_v132=bounds([r['saved_vs_v132'] for r in changes if r['mode'] != 2]),
                                Sandman32_clocks=bounds([r['current'] for r in sandman]),
                                Sandman32_saved_vs_v132=bounds([r['saved_vs_v132'] for r in sandman]),
                                best_Sandman_gap=min(r['current'] for r in sandman) - 124439,
                                highest_component_load_end=max(s['load_address'] + s['bytes'] for s in build['sections']),
                                comparison=changes))
    assert set(direct_digests) == {'f925b8f9d91d879e97217718e8558199c0787d6520dc383190e894b0df7c76a4'}
    assert set(matcher_digests) == {'6fa439f5684ac32e426d844422e611f0b4d8a03b3816a9b28085a02981475219'}
    for path in (Path(__file__), ROOT / 'src/NativeForegroundStreamFinish.s', ROOT / 'tools/generate_native_fg_finish_v133.py',
                 ROOT / 'tools/build_native_fg_finish_v133.py', ROOT / 'tools/test_native_fg_finish_v133.py',
                 ROOT / 'tools/test_native_fg_finish_matcher_v133.py', ROOT / 'tools/test_native_fg_finish_faults_v133.py',
                 ROOT / 'docs/native_fg_finish_v133.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True, previous_goal_turn='progress', component_only=True, prototype_only=True,
                  production_selected=False, goal_complete=False, ship_eligible=False, new_release=False,
                  private_streaming_foreground_finish_in_ASM=True, generic_C_finish_unchanged=True,
                  all_alignment_read_decode_and_final_epoch_guards_retained=True,
                  raw_scratch=[349, 373], decoded_scratch=[374, 397], foreground_arena_peak_bytes_used=398,
                  foreground_arena_allocation=432, static_SRAM_added=0, caller_SRAM_added=0, SPI_allocation_added=0,
                  no_persistent_cache_or_asset_format_change=True, SPI_reads_and_writes_unchanged=True,
                  actual_AVR_and_kernel_SPI_executed_in_model=True, original_C_foreground_and_commands_exact=True,
                  whole_application_fit_verified=False, complete_actual_raster_pixels_verified=False,
                  full_preparation_deadline_verified=False, physical_preempting_ISR_executed=False,
                  current_field469_and_whole_bout_verified=False, perfect_1_to_1_Mac_mechanics_verified=False,
                  new_original_ROM_execution=False, single_padded_UZE_dependency_requirement_preserved=True,
                  comparison=comparisons, direct_semantic_sha256=direct_digests[0], matcher_semantic_sha256=matcher_digests[0],
                  release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS private ASM foreground finish:', len(bindings), 'bindings;971 direct/974 matcher cases/compiler;',
          'all65536 alignments and12 targeted recoveries/compiler; full goal INCOMPLETE', flush=True)


if __name__ == '__main__':main()
