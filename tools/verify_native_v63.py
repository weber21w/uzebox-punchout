#!/usr/bin/env python3
"""Bind interval staging, assembly vector decoding, real SPI and ROM replays."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-motion-verification-v63.json';bindings={}
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or h==expected,path
        assert bindings.get(str(path.resolve()),h)==h,path
        bindings[str(path.resolve())]=h;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for source,h in v['source_bindings'].items():bind(Path(source),h)
        return v
    previous=report(ROOT/'build/native-motion-verification-v62.json')
    vectors=[report(ROOT/'build'/n/'validation.json') for n in ('native-foreground-vector-avr-v63','native-foreground-vector-gcc16-v63')]
    rows=[report(ROOT/'build'/n/'validation.json') for n in ('native-foreground-rows-avr-v63','native-foreground-rows-gcc16-v63')]
    cores=[report(ROOT/'build'/n/'validation.json') for n in ('native-foreground-interval-core-smoke-v63','native-foreground-interval-core-rest-v63')]
    windows=report(ROOT/'build/native-full-windows-v63/validation.json')
    assert windows['exact_records']==38563 and windows['profiles']==14
    assert windows['all_22byte_masked_windows_bank_contained'] and windows['only_literal_window_pixels_used']
    assert not windows['new_raster_implemented'] and not windows['cache_removal_implemented'] and not windows['scanline_and_field_timing_verified']
    for v in vectors:
        assert v['component_only'] and not v['runtime_integrated'] and not v['ship_eligible']
        assert v['host_vector_queries']==13008 and v['host_single_equivalences']==104064
        assert v['decoder_differentials']==4615 and v['vector_SPI_queries']==168 and v['profiles']==14
        assert v['transfer_fault_cases']==27 and v['minimum_SPI_read_gap']>=16
        assert v['assembly_decoder'] and v['matching_lookup_still_C']
        assert v['decoder_clocks'][0]==22921730 and v['decoder_clocks'][0]<v['decoder_clocks'][1]
        assert v['decoder_maximum_clocks'][0]==6596
    for v in rows:
        assert v['component_only'] and not v['runtime_integrated'] and not v['ship_eligible']
        assert v['real_AVR_interval_preparation'] and v['assembly_key_events_vector_decoder'] and v['lookup_and_coordinator_still_C']
        assert v['profiles']==14 and len(v['cases'])==22
        assert {c['match'] for c in v['cases']}==set(range(14))
        assert all(c['rows']==144 and c['staged_bytes']==432 for c in v['cases'])
        assert v['workspace_bytes']==324 and v['frame_token_bytes']==6 and v['new_static_SRAM_bytes']==0
        assert v['minimum_SPI_read_gap']>=16 and v['minimum_payload_write_gap']>=16
        assert v['active_raster_storage_unchanged'] and v['malformed_staging_rejections']==6
        assert not v['whole_game_preparation_deadline_verified']
        assert v['deadline_rejection']['detected'] and not v['deadline_rejection']['ready']
        assert v['deadline_rejection']['limit']==124440 and v['deadline_rejection']['private_bytes_written']==198
        assert len(v['baselines'])==3 and all(b['interval_clocks']*9<b['per_line_clocks'] for b in v['baselines'])
        assert all(c['clocks']>124440 for c in v['cases'])
    assert [b['interval_clocks'] for b in rows[0]['baselines']]==[213729,244458,244827]
    assert [b['per_line_clocks'] for b in rows[0]['baselines']]==[2082038,2367304,2328446]
    assert [b['interval_clocks'] for b in rows[1]['baselines']]==[213673,243914,244107]
    assert [b['per_line_clocks'] for b in rows[1]['baselines']]==[1983080,2273884,2232522]
    cases=[]
    for v in cores:
        assert v['host_core_integration'] and v['original_ROM_executed'] and v['early_boundary']==0xa644
        assert v['interval_vector_preparation'] and v['private_SPI_row_staging'] and v['workspace_bytes']==324
        assert v['Present_RAM_unchanged'] and v['original_ROM_foreground_pixels_and_positions_verified']
        assert v['Mac_PPU_shadow_verified'] and v['native_resident_ROM_reads'] and v['real_seed_and_foreground_index']
        assert not v['snapshot_or_frame_selectors'] and not v['mid_bout_resynchronization'] and not v['invincible']
        assert not v['production_frontend_selected'] and not v['AVR_full_target_verified'] and not v['ship_eligible']
        assert not v['final_composited_fight_pixels_verified'] and not v['field469_timing_verified'] and not v['whole_bout_pacing_verified']
        cases.extend(v['cases'])
    assert len(cases)==28 and {(c['match'],c['profile']) for c in cases}=={(m,p) for m in range(14) for p in ('defense','pressure')}
    assert all(c['fields']==512 and c['foreground_rows']==73728 and c['first_difference'] is None for c in cases)
    assert sum(v['fields'] for v in cores)==14336 and sum(v['foreground_scanlines'] for v in cores)==2064384
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',previous['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_foreground_intervals.md'):bind(path)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v62.json',release_sha256=previous['release_sha256'],
        allocated_layout='native-foreground-allocated-v62',capacity=131072,minimum_free_bytes=4670,
        assembly_foreground_vector_decoder=True,interval_preparation_implemented=True,
        real_AVR_SPI_staging_verified=True,host_core_interval_fields=14336,host_core_source_scanlines=2064384,
        full_22byte_source_windows_exact=True,full_22byte_masked_raster_implemented=False,
        foreground_workspace_bytes=324,frame_token_bytes=6,new_static_SRAM_bytes=0,
        source_lookup_and_coordination_still_C=True,all_performance_critical_elements_in_assembly=False,
        source_preparation_alone_exceeds_optimistic_budget=True,full_native_frontend_integrated=False,
        whole_game_preparation_deadline_verified=False,field469_handoff_verified=False,whole_bout_pacing_verified=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        original_native_composited_fight_pixels_verified=False,real_preempting_IRQ_SPI_admission_verified=False,
        independent_unseen_fuzz_source_catalog_coverage_verified=False,
        packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v63:',len(bindings),'bindings; interval source staging and assembly decode; goal ACTIVE / INCOMPLETE')

if __name__=='__main__':main()
