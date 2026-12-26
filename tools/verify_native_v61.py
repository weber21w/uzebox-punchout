#!/usr/bin/env python3
"""Bind foreground source coverage/allocation to existing native AVR proofs."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT/'build/native-motion-verification-v61.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert expected is None or actual == expected, path
        assert bindings.get(str(path.resolve()), actual) == actual, path
        bindings[str(path.resolve())] = actual
        return raw

    def report(path):
        value = json.loads(bind(path))
        assert value['passed'], path
        for source, digest in value['source_bindings'].items():
            bind(Path(source), digest)
        return value

    previous = report(ROOT/'build/native-motion-verification-v60.json')
    before = report(ROOT/'build/native-foreground-atlas-v61/validation.json')
    supplement = report(ROOT/'build/native-foreground-supplement-v61/validation.json')
    allocated = report(ROOT/'build/native-foreground-allocated-v61/validation.json')
    after = report(ROOT/'build/native-foreground-confirm-v61/validation.json')
    cache = report(ROOT/'build/native-foreground-cache-v61/validation.json')
    units = [report(ROOT/'build'/name/'validation.json') for name in
             ('native-foreground-records-avr-v61', 'native-foreground-records-gcc16-v61')]
    for value in (before, after):
        assert value['audit_only'] and not value['runtime_integrated'] and not value['ship_eligible']
        assert value['original_ROM_display_captures'] and value['port_all_sprite_rules']
        assert value['preserved_existing_port_palette'] and value['fields'] == 14336
        assert value['independent_semantic_owner_walk'] and not value['snapshot_index_runtime_selection']
        assert not value['selector_or_placement_verified'] and not value['live_palette_animation_verified']
        assert value['counters']['missing_pose_fields'] == 2588
        assert value['counters']['live_palette_changed_fields'] == 108
    assert not before['all_foreground_rows_available'] and after['all_foreground_rows_available']
    assert before['counters']['fields_with_unavailable_rows'] == 417
    assert before['counters']['unavailable_rows'] == 34137
    assert before['counters']['unavailable_rows_found_mirrored'] == 9799
    assert after['counters'].get('unavailable_rows', 0) == 0
    summaries = [json.loads(bind(ROOT/'build/native-foreground-confirm-v61'/
                                f'm{match:02}-semantic-summary.json')) for match in range(14)]
    assert sum(s['row_input_checks'] for s in summaries) == 1124064
    assert sum(s['unique_semantic_rows'] for s in summaries) == 63032
    assert all(s['semantic_aliases'] == s['missing_strips'] == 0 for s in summaries)
    assert supplement['all_missing_strips_encodable'] and supplement['all_old_record_RGB_unchanged']
    assert supplement['old_IDs_and_records_byte_exact'] and supplement['first_RGB_page_unchanged']
    edits = [(c['match'], c['table_edits']) for c in supplement['cases'] if c['table_edits']]
    assert edits == [(12, [dict(code=246, colors=[23, 164, 23])])]
    assert allocated['capacity'] == 131072 and allocated['minimum_free_bytes'] == 1308
    assert allocated['added_records'] == 473 and allocated['all_audited_foreground_strips_allocated']
    assert allocated['old_record_IDs_and_RGB_unchanged'] and allocated['retained_ROM_graphics_and_audio']
    assert allocated['glyph_metadata_operands_unchanged'] and allocated['first_RGB_page_unchanged']
    assert not allocated['semantic_resolver_integrated'] and not allocated['production_selected']
    assert len(allocated['cases']) == 14 and all(c['packet_segments'] == 1 for c in allocated['cases'])
    assert [c['added_records'] for c in allocated['cases']] == [0, 0, 0, 164, 17, 0, 0, 0, 90, 4, 82, 0, 116, 0]
    for match in (0, 1, 2, 5, 6, 7, 11, 13):
        old = bind(ROOT/'build/native-source-cache-allocated-v57'/f'fight-{match:02}.bin')
        new = bind(ROOT/'build/native-foreground-allocated-v61'/f'fight-{match:02}.bin')
        assert old == new
    for value in units:
        assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
        assert value['real_record_differentials'] == 38526 and value['profiles'] == 14
        assert value['synthetic_window_cases'] == 1016 and value['fallback_differentials'] == 258
        assert value['malformed_and_API_cases'] == 19 and value['epoch_corruption_fault_cases'] == 4
        assert value['native_completed_SPI_reads'] and value['minimum_SPI_read_gap'] >= 16 and value['SPI_writes'] == 0
    assert cache['component_only'] and not cache['runtime_integrated'] and not cache['ship_eligible']
    assert cache['host_source_records'] == cache['host_hot_hits'] == 38526
    assert cache['AVR_profiles'] == 14 and cache['real_kernel_SPI_reads_and_writes']
    assert cache['workspace_bytes'] == 448 and cache['cache_state_bytes'] == 20
    assert cache['partial_write_faults_and_recoveries'] == 954 and cache['read_faults_and_recoveries'] == 42
    assert cache['malformed_layout_rejections'] == 14 and cache['minimum_SPI_read_gap'] >= 16
    assert cache['deadline_rejection']['detected'] and not cache['deadline_rejection']['ready']
    bind(ROOT/'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])
    for path in (ROOT/'docs/native_foreground_atlas.md', Path(__file__)):
        bind(path)
    result = dict(passed=True, goal_complete=False, ship_eligible=False, new_release=False,
        previous_checkpoint='native-motion-verification-v60.json', release_sha256=previous['release_sha256'],
        original_ROM_display_fields=14336, displayed_snapshots=7806,
        independent_semantic_scanline_checks=1124064, unique_semantic_inputs=63032,
        added_foreground_records=473, total_current_records=38526, capacity=131072, minimum_free_bytes=1308,
        all_audited_foreground_source_pixels_available=True, all_old_record_IDs_and_RGB_unchanged=True,
        new_allocated_layout='native-foreground-allocated-v61', native_assembly_reader_verified_both_compilers=True,
        all_performance_critical_elements_in_assembly=False, full_native_frontend_integrated=False,
        field469_handoff_verified=False, whole_bout_pacing_verified=False,
        full_target_flash_fit_verified=False, full_target_SRAM_and_stack_verified=False,
        original_native_gameplay_pixels_verified=False, whole_game_preparation_deadline_verified=False,
        live_palette_animation_verified=False, semantic_foreground_resolver_integrated=False,
        packaging_requirement=previous['packaging_requirement'], source_bindings=bindings)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    output.write_text(json.dumps(result, indent=2)+'\n')
    print('PASS v61:', len(bindings), 'bindings; exact foreground source additions; goal ACTIVE / INCOMPLETE')


if __name__ == '__main__':
    main()
