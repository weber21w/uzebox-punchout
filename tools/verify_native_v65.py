#!/usr/bin/env python3
"""Bind actual FG64 allocations, assembly boundaries, staging and ROM replay."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-motion-verification-v65.json';bindings={}
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest()
        assert expected is None or h==expected,path
        assert bindings.get(str(path.resolve()),h)==h,path
        bindings[str(path.resolve())]=h;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for source,h in v['source_bindings'].items():bind(Path(source),h)
        return v
    prior=report(ROOT/'build/native-motion-verification-v64.json')
    allocated=report(ROOT/'build/native-foreground-fixed-allocated-v65/validation.json')
    assert allocated['foreground_index']=='FG64' and allocated['capacity']==131072
    assert allocated['minimum_free_bytes']==3990 and allocated['profiles']==14
    assert all(allocated[k] for k in ('complete_original_ROM_banks_retained','all_graphics_rows_and_audio_retained','all_old_source_IDs_retained','glyph_metadata_operands_unchanged'))
    assert len(allocated['cases'])==14 and {c['match'] for c in allocated['cases']}==set(range(14))
    comparisons=[]
    for compiler in ('avr','gcc16'):
        decode=report(ROOT/f'build/native-foreground-fixed-decode-{compiler}-v65/validation.json')
        key=report(ROOT/f'build/native-foreground-key-fast-{compiler}-v65/validation.json')
        previous=report(ROOT/f'build/native-foreground-rows-matcher-{compiler}-v64/validation.json')
        assert decode['decoder_differentials']==4388 and decode['real_key_cases']==3210
        assert decode['assembly_decoder'] and decode['output_atomic'] and decode['profiles']==14
        assert decode['clocks'][0]==2755650 and decode['maximum_clocks'][0]==834
        assert decode['clocks'][0]<decode['clocks'][1]
        assert key['differential_cases']==4467 and key['full_buffer_single_pass']
        assert key['new_static_SRAM_bytes']==0 and key['assembly_saved_register_bytes']==12
        staged=[]
        for variant in ('','fast-'):
            rows=report(ROOT/f'build/native-foreground-fixed-{variant}rows-{compiler}-v65/validation.json')
            faults=report(ROOT/f'build/native-foreground-fixed-{variant}faults-{compiler}-v65/validation.json')
            profile=report(ROOT/f'build/native-foreground-fixed-{variant}profile-{compiler}-v65/validation.json')
            assert rows['profiles']==14 and len(rows['cases'])==len(rows['baselines'])==22
            assert rows['assembly_matching'] and rows['fixed_vector_decoder']
            assert rows['workspace_bytes']==324 and rows['frame_token_bytes']==6 and rows['new_static_SRAM_bytes']==0
            assert rows['minimum_SPI_read_gap']>=17 and rows['minimum_payload_write_gap']>=17
            assert rows['active_raster_storage_unchanged'] and rows['malformed_staging_rejections']==6
            assert rows['deadline_rejection']['detected'] and not rows['deadline_rejection']['ready']
            assert rows['deadline_rejection']['limit']==124440 and not rows['whole_game_preparation_deadline_verified']
            assert faults['assembly_C_matcher_differentials']==1157 and faults['byte_epoch_fault_cases']==477
            assert faults['malformed_header_rejections']==27 and faults['format']=='FG64'
            assert faults['output_atomic_on_interruption'] and faults['logical_epoch_faults_not_real_preempting_ISR']
            assert faults['minimum_SPI_read_gap']>=17
            assert sum(c['clocks'] for c in profile['exclusive_function_clocks'])==profile['clocks']
            assert not any(c['function']=='<unclassified>' for c in profile['exclusive_function_clocks'])
            for old,new in zip(previous['cases'],rows['cases']):
                assert (old['match'],old['snapshot'])==(new['match'],new['snapshot'])
                assert new['rows']==144 and new['staged_bytes']==432 and new['clocks']<old['clocks']
            for v in (rows,faults,profile):assert v['component_only'] and not v['runtime_integrated'] and not v['ship_eligible']
            staged.append(rows)
        for old,new in zip(staged[0]['cases'],staged[1]['cases']):assert new['clocks']<old['clocks']
        assert staged[1]['single_pass_full_capacity_key']
        assert sum(c['clocks']<=124440 for c in staged[1]['cases'])==4
        for m in (0,11,12):
            comparisons.append(dict(compiler=compiler,match=m,
                old=next(c['clocks'] for c in previous['cases'] if c['match']==m),
                fixed=next(c['clocks'] for c in staged[0]['cases'] if c['match']==m),
                fast=next(c['clocks'] for c in staged[1]['cases'] if c['match']==m)))
    cores=[report(ROOT/f'build/native-foreground-fixed-core-{n}-v65/validation.json') for n in ('smoke','rest')]
    cases=[]
    for v in cores:
        assert v['predecoded_FG64'] and v['host_C_frontend_model'] and not v['assembly_runtime_execution']
        assert v['original_ROM_executed'] and v['early_boundary']==0xa644 and v['Present_RAM_unchanged']
        assert v['interval_vector_preparation'] and v['private_SPI_row_staging']
        assert v['original_ROM_foreground_pixels_and_positions_verified'] and v['Mac_PPU_shadow_verified']
        assert v['native_resident_ROM_reads'] and v['real_seed_and_foreground_index']
        assert not any(v[k] for k in ('production_frontend_selected','AVR_full_target_verified','ship_eligible','snapshot_or_frame_selectors','mid_bout_resynchronization','invincible','final_composited_fight_pixels_verified','field469_timing_verified','whole_bout_pacing_verified'))
        cases.extend(v['cases'])
    assert len(cases)==28 and {(c['match'],c['profile']) for c in cases}=={(m,p) for m in range(14) for p in ('defense','pressure')}
    assert all(c['fields']==512 and c['foreground_rows']==73728 and c['first_difference'] is None for c in cases)
    assert sum(v['fields'] for v in cores)==14336 and sum(v['foreground_scanlines'] for v in cores)==2064384
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_foreground_fixed.md'):bind(path)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v64.json',release_sha256=prior['release_sha256'],
        allocated_layout='native-foreground-fixed-allocated-v65',capacity=131072,minimum_free_bytes=3990,
        FG64_actual_allocation_verified=True,assembly_fixed_vector_decoder=True,assembly_full_buffer_single_pass_key=True,
        exact_row_table_AVR_fields_per_variant_per_compiler=22,initial_field_costs=comparisons,
        executed_ROM_host_fields=14336,executed_ROM_host_foreground_scanlines=2064384,
        real_AVR_SPI_stage_verified=True,unseen_catalog_fuzz_verified=False,
        some_foreground_stage_samples_exceed_optimistic_budget=True,full_native_frontend_integrated=False,
        all_performance_critical_elements_in_assembly=False,checked_IO_and_final_commit_still_C=True,
        whole_game_preparation_deadline_verified=False,field469_handoff_verified=False,whole_bout_pacing_verified=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        original_native_composited_fight_pixels_verified=False,real_preempting_IRQ_SPI_admission_verified=False,
        double_expanded_source_cache_implemented=False,packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v65:',len(bindings),'bindings; allocated FG64 / one-pass ASM keys / ROM replay; goal ACTIVE / INCOMPLETE')

if __name__=='__main__':main()
