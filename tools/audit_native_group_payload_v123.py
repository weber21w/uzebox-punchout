#!/usr/bin/env python3
"""Bind grouped ASM parser equivalence, full producer checks and target limits."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-group-payload-verification-v123.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        h = hashlib.sha256(raw).hexdigest()
        assert expected is None or expected == h, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    def report(path):
        value = json.loads(bind(path))
        assert value['passed'], path
        for source, h in value['source_bindings'].items():
            if source in bindings:
                assert bindings[source] == h, source
            else:
                bind(source, h)
        return value

    previous = report(ROOT / 'build/native-packed-graphics-verification-v122.json')
    assert not previous['ship_eligible'] and previous['graphics_bytes_saved'] == 1792
    comparisons = []
    unit_digests = []

    def key(field):
        return tuple(field[k] for k in ('family', 'match', 'snapshot_file', 'snapshot', 'tired', 'buffer', 'wide'))

    def bounds(values):
        return [min(values), max(values)]

    for cc, fields, flash, stack in (('avr', 5, 62534, 409), ('gcc16', 20, 61976, 452)):
        build = report(ROOT / f'build/native-group-payload-renderer-{cc}-v123/validation.json')
        oldbuild = report(ROOT / f'build/native-sparse-renderer-{cc}-v119/validation.json')
        unit = report(ROOT / f'build/native-group-payload-{cc}-v123/validation.json')
        live = report(ROOT / f'build/native-group-payload-live-{cc}-v123/validation.json')
        old = report(ROOT / f'build/native-sparse-live-{cc}-v119/validation.json')
        faults = report(ROOT / f'build/native-group-payload-faults-{cc}-v123/validation.json')
        assert build['grouped_payload_and_expansion_in_assembly']
        assert build['allocated_flash_bytes'] == flash
        assert build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping']
        assert not build['packed_v122_maps_integrated'] and not build['complete_application_fit_verified']
        assert next(s['bytes'] for s in build['sections'] if s['name'] == '.data') == 58
        assert unit['actual_AVR'] and not unit['actual_kernel_SPI_executed']
        assert unit['cases'] == 8118 and unit['counts']['payload-all-unique-catalog'] == 1771
        assert unit['counts']['expand-all-flags-lengths'] == 3584
        assert unit['all_flags_and_short_lengths'] and unit['scalar_large_payload_fallback_preserved']
        assert unit['exact_results_state_IO_and_caller_ABI'] and unit['failed_expand_destination_atomic']
        assert unit['maximum_stack_bytes']['PO_NativeIndependent_GroupExpand'] == 2
        assert unit['clock_ranges']['payload-all-unique-catalog']['saving_min'] > 0
        unit_digests.append(unit['result_sha256'])
        assert len(live['fields']) == fields and live['profiles'] == 3
        assert live['maximum_stack_bytes'] == stack < old['maximum_stack_bytes']
        assert live['faults'] == old['faults']
        for value in (live, faults):
            assert value['foreground_and_semantic_rows_equal_verified_original_C']
            assert value['all_SPI_commands_exact'] and value['old_front_and_all_source_pixels_unchanged']
            assert value['actual_atomic_publication_executed'] and not value['oracle_foreground_supplied_to_AVR']
            assert not value['whole_bout_pacing_verified'] and not value['field469_verified']
        old_fields = {key(field): field for field in old['fields']}
        changes = []
        for field in live['fields']:
            baseline = old_fields[key(field)]
            assert (field['semantic_sha256'], field['command_sha256']) == (baseline['semantic_sha256'], baseline['command_sha256'])
            assert tuple(field[k] for k in ('payload_reads', 'payload_writes', 'metadata_payload_reads')) == tuple(baseline[k] for k in ('payload_reads', 'payload_writes', 'metadata_payload_reads'))
            old_updates = {row['label']: row for row in baseline['reuse']}
            assert len(field['reuse']) == len(baseline['reuse'])
            for update in field['reuse']:
                prior = old_updates[update['label']]
                identical = ('mode', 'dirty_rows', 'payload_reads', 'payload_writes', 'command_writes', 'command_sha256')
                assert tuple(update[k] for k in identical) == tuple(prior[k] for k in identical)
                assert sum(update['instruction_profile'].values()) == update['prepare_clocks']
                changes.append(dict(match=field['match'], snapshot=field['snapshot'], buffer=field['buffer'], wide=field['wide'],
                                    label=update['label'], mode=update['mode'], dirty_rows=update['dirty_rows'],
                                    previous=prior['prepare_clocks'], current=update['prepare_clocks'],
                                    saved_clocks=prior['prepare_clocks'] - update['prepare_clocks']))
        assert len(faults['fields']) == 1 and faults['fields'][0]['snapshot'] == 146
        assert faults['fields'][0]['snapshot_file'] == 'm13-defense.snapshots.z'
        for site in ('entry', 'first-store', 'return'):
            for event in ('epoch', 'close', 'owner'):
                assert faults['faults']['payload-' + site + '-' + event] == 1
        assert faults['faults']['payload-fresh-cold-recovery'] == 9
        recoveries = [row for row in faults['fields'][0]['reuse'] if row['label'].startswith('payload-recovery-')]
        assert len(recoveries) == 9 and all(row['mode'] == 1 and row['command_writes'] == 1520 for row in recoveries)
        ref_cold = [row for row in changes if row['match'] == 13 and row['snapshot'] == 146 and row['label'] == 'cold']
        assert ref_cold and all(row['saved_clocks'] > 7000 for row in ref_cold)
        sandman = [row for row in changes if row['match'] == 11 and row['dirty_rows'] == 32]
        assert all(row['current'] > 124439 for row in sandman)
        canonical = [row for row in changes if not row['label'].startswith('sparse-fault-recovery-')]
        comparisons.append(dict(compiler=cc, previous_component_flash=oldbuild['allocated_flash_bytes'],
                                component_flash=flash, flash_bytes_saved=oldbuild['allocated_flash_bytes'] - flash,
                                component_static_data=58, previous_live_stack=old['maximum_stack_bytes'],
                                component_live_stack=stack, unit_cases=8118, live_base_fields=fields,
                                canonical_preparations=len(canonical), actual_payload_faults=9, fresh_cold_recoveries=9,
                                referee_cold_saved_clocks=bounds([row['saved_clocks'] for row in ref_cold]),
                                all_measured_saved_clocks=bounds([row['saved_clocks'] for row in changes]),
                                Sandman32_clocks=bounds([row['current'] for row in sandman]),
                                invalid_expand_can_cost_more_clocks=True,
                                highest_component_load_end=max(s['load_address'] + s['bytes'] for s in build['sections']),
                                actual_application_not_packageable=True, comparison=changes,
                                unit_clock_ranges=unit['clock_ranges']))
    assert len(set(unit_digests)) == 1
    for path in (Path(__file__), ROOT / 'src/NativeIndependentGroupPayload.s',
                 ROOT / 'tools/generate_native_group_payload_v123.py',
                 ROOT / 'tools/build_native_group_payload_renderer_v123.py',
                 ROOT / 'tools/test_native_group_payload_v123.py',
                 ROOT / 'tools/test_native_group_payload_live_v123.py', ROOT / 'docs/native_group_payload_v123.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, h in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    result = dict(passed=True, component_only=True, goal_complete=False, ship_eligible=False, new_release=False,
                  previous_goal_turn='progress', previous_checkpoint='native-packed-graphics-verification-v122.json',
                  grouped_raw_expansion_and_payload_in_ASM=True, unit_cases_per_compiler=8118,
                  all_1771_unique_current_payloads_and_rejection_fallbacks_checked=True,
                  actual_full_producer_and_kernel_SPI_executed=True,
                  actual_original_C_semantic_rows_and_SPI_commands_exact=True,
                  actual_payload_entry_commit_return_epoch_close_owner_failures_checked=True,
                  fresh_epoch_cold_recovery_per_compiler=9, source_images_and_old_front_unchanged=True,
                  static_SRAM_added=0, caller_SRAM_added=0, SPI_bytes_added=0,
                  packed_v122_maps_remain_separate=True, comparison=comparisons,
                  full_application_graphics_renderer_audio_kernel_fit_verified=False,
                  complete_actual_raster_pixels_verified=False, physical_preempting_ISR_executed=False,
                  full_preparation_deadline_verified=False, current_field469_and_whole_bout_verified=False,
                  perfect_1_to_1_Mac_mechanics_verified=False, new_original_ROM_execution=False,
                  single_padded_UZE_dependency_requirement_preserved=True,
                  release_sha256=release, unit_result_sha256=unit_digests[0], source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS grouped payload checkpoint:', len(bindings), 'bindings;8118 unit cases/compiler;',
          'real producer and raw-commit IRQ recovery; full target/deadline INCOMPLETE', flush=True)


if __name__ == '__main__':
    main()
