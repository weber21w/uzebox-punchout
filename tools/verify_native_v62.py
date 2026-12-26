#!/usr/bin/env python3
"""Audit live foreground keys, allocated indexes, SPI execution and core hook."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v62.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n');bindings={}
    def bind(path,expected=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert expected is None or actual==expected,path
        assert bindings.get(str(path.resolve()),actual)==actual,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for source,digest in value['source_bindings'].items():bind(Path(source),digest)
        return value
    previous=report(ROOT/'build/native-motion-verification-v61.json')
    compiled=report(ROOT/'build/native-foreground-index-v62/validation.json')
    allocated=report(ROOT/'build/native-foreground-allocated-v62/validation.json')
    keys=[report(ROOT/'build'/n/'validation.json') for n in ('native-foreground-key-avr-v62','native-foreground-key-gcc16-v62')]
    lookups=[report(ROOT/'build'/n/'validation.json') for n in ('native-foreground-index-avr-v62','native-foreground-index-gcc16-v62')]
    events=[report(ROOT/'build'/n/'validation.json') for n in ('native-foreground-events-avr-v62','native-foreground-events-gcc16-v62')]
    cores=[report(ROOT/'build'/n/'validation.json') for n in ('native-foreground-core-smoke-v62','native-foreground-core-rest-v62')]
    records=report(ROOT/'build/native-foreground-records-avr-v62/validation.json')
    assert compiled['format']=='FG62' and compiled['exact_live_sprite_keys'] and not compiled['snapshot_or_frame_selectors']
    assert compiled['independent_source_and_position_checks'] and len(compiled['cases'])==14
    assert sum(c['normalized_keys'] for c in compiled['cases'])==1605
    assert sum(c['added_alignment_or_CHR_fine_records'] for c in compiled['cases'])==37
    assert sum(c['packet_growth'] for c in compiled['cases'])==398
    assert all(c['index_size_fits_total_free'] and c['unobserved_unavailable_fine_rows']==c['unobserved_geometry_failures']==0 for c in compiled['cases'])
    assert allocated['foreground_index']=='FG62' and allocated['source_cache']=='SC57'
    assert allocated['legacy_pose_frontend_disabled'] and not allocated['production_selected']
    assert allocated['capacity']==131072 and allocated['minimum_free_bytes']==4670
    assert allocated['complete_original_ROM_banks_retained'] and allocated['all_graphics_rows_and_audio_retained']
    assert allocated['all_old_source_IDs_retained'] and allocated['glyph_metadata_operands_unchanged']
    assert sum(c['records'] for c in allocated['cases'])==38563
    assert all(c['packet_segments']==1 for c in allocated['cases'])
    for case in allocated['cases']:
        image=bind(ROOT/'build/native-foreground-allocated-v62'/f"fight-{case['match']:02}.bin",case['sha256'])
        assert len(image)==131072 and image[32778:32780]==b'\0\0' and image[32800:32804]==b'\0'*4
    for value in keys:
        assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
        assert value['differential_cases']==4467 and value['cases_from_original_display']==1888
        assert value['counters']==dict(nonempty=3285,invalid=1027,empty=155)
        assert value['assembly_nonempty_clocks']==11300778 and value['assembly_nonempty_clocks']<value['C_nonempty_clocks']
        assert value['new_static_SRAM_bytes']==0 and value['maximum_caller_output_bytes']==249
        assert value['phase_and_translation_normalized'] and value['priority_for_pixel_composition_preserved_in_original_key']
    for value in lookups:
        assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
        assert value['host_queries']==52074 and value['host_pixel_placement_checks']==29408
        assert value['host_transfer_fault_cases']==27 and value['malformed_header_rejections']==12
        assert value['strict_unknown_keys']==256 and value['AVR_queries']==2319 and value['AVR_profiles']==14
        assert value['real_completed_SPI_reads'] and value['SPI_writes']==0 and value['minimum_SPI_read_gap']>=16
        assert value['C_lookup'] and value['state_bytes']==22 and not value['whole_game_preparation_deadline_verified']
    for value in events:
        assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
        assert value['differential_cases']==4065 and value['original_AVR_cases']==472
        assert value['original_display_snapshots']==7806 and value['constant_key_scanline_checks']==1640160
        assert value['weighted_key_intervals']==221613 and value['per_scanline_key_calls']==2064384
        assert value['maximum_intervals_per_original_field']==23 and value['caller_event_bytes']==18
        assert value['assembly_clocks']==8580058 and value['assembly_clocks']<value['C_clocks']
        assert value['new_static_SRAM_bytes']==0 and not value['lookup_vector_reuse_implemented']
    cases=[]
    for value in cores:
        assert value['host_core_integration'] and value['original_ROM_executed'] and value['early_boundary']==0xa644
        assert value['native_resident_ROM_reads'] and value['real_seed_and_foreground_index'] and value['Present_RAM_unchanged']
        assert not value['snapshot_or_frame_selectors'] and not value['mid_bout_resynchronization'] and not value['invincible']
        assert value['original_ROM_foreground_pixels_and_positions_verified'] and value['Mac_PPU_shadow_verified']
        assert not value['final_composited_fight_pixels_verified'] and not value['AVR_full_target_verified']
        assert not value['field469_timing_verified'] and not value['whole_bout_pacing_verified'] and not value['ship_eligible']
        cases.extend(value['cases'])
    assert len(cases)==28 and {(c['match'],c['profile']) for c in cases}=={(m,p) for m in range(14) for p in ('defense','pressure')}
    assert all(c['fields']==512 and c['foreground_rows']==73728 and c['first_difference'] is None for c in cases)
    assert sum(v['fields'] for v in cores)==14336 and sum(v['foreground_scanlines'] for v in cores)==2064384
    assert records['real_record_differentials']==38563 and records['profiles']==14 and records['native_completed_SPI_reads']
    assert records['synthetic_window_cases']==1016 and records['fallback_differentials']==258
    assert records['malformed_and_API_cases']==19 and records['epoch_corruption_fault_cases']==4
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',previous['release_sha256'])
    for path in (ROOT/'docs/native_foreground_index.md',Path(__file__)):bind(path)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v61.json',release_sha256=previous['release_sha256'],
        native_foreground_key_and_event_generator_in_assembly=True,native_SPI_lookup_still_C=True,
        allocated_live_foreground_index=True,allocated_layout='native-foreground-allocated-v62',
        capacity=131072,minimum_free_bytes=4670,normalized_source_keys=1605,current_record_IDs=38563,
        live_host_core_foreground_fields=14336,live_host_core_foreground_scanlines=2064384,
        early_A644_source_pixels_and_positions_verified=True,snapshot_or_frame_runtime_selection=False,
        event_key_intervals=221613,per_scanline_key_calls=2064384,event_vector_reuse_integrated=False,
        all_performance_critical_elements_in_assembly=False,full_native_frontend_integrated=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        field469_handoff_verified=False,whole_bout_pacing_verified=False,
        original_native_composited_fight_pixels_verified=False,whole_game_preparation_deadline_verified=False,
        independent_unseen_fuzz_source_catalog_coverage_verified=False,
        packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v62:',len(bindings),'bindings; live source selection and assembly keys/events; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
