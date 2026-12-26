#!/usr/bin/env python3
"""Bind paired-cache ownership/raster recovery and actual checked SPI reads."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-motion-verification-v66.json';bindings={}
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest()
        assert expected is None or h==expected,path
        assert bindings.get(str(path.resolve()),h)==h,path
        bindings[str(path.resolve())]=h;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for p,h in v['source_bindings'].items():bind(Path(p),h)
        return v
    prior=report(ROOT/'build/native-motion-verification-v65.json')
    allocation=report(ROOT/'build/native-source-pair-allocated-v66/validation.json')
    assert allocation['source_pair']=='DP66' and allocation['foreground_index']=='FG64'
    assert allocation['profiles']==14 and allocation['capacity']==131072 and allocation['minimum_free_bytes']==534
    assert all(allocation[k] for k in ('complete_original_ROM_banks_retained','all_graphics_rows_and_audio_retained','all_old_source_IDs_retained','glyph_metadata_operands_unchanged','old_cache_pixels_and_tags_unchanged','per_cache_dirty_bytes'))
    assert allocation['cases'][11]['metadata_segments']==5
    comparisons=[]
    for compiler in ('avr','gcc16'):
        generic=report(ROOT/f'build/native-foreground-checked-read-{compiler}-v66/validation.json')
        spi=report(ROOT/f'build/native-foreground-read-spi-{compiler}-v66/validation.json')
        faults=report(ROOT/f'build/native-foreground-read-spi-faults-{compiler}-v66/validation.json')
        generic_rows=report(ROOT/f'build/native-foreground-read-rows-{compiler}-v66/validation.json')
        old=report(ROOT/f'build/native-foreground-fixed-fast-rows-{compiler}-v65/validation.json')
        rows=report(ROOT/f'build/native-foreground-read-spi-rows-{compiler}-v66/validation.json')
        paired_rows=report(ROOT/f'build/native-paired-foreground-rows-{compiler}-v66/validation.json')
        assert generic['differentials']==2894 and generic['assembly_checked_read'] and generic['partial_read_failure_preserved']
        assert spi['differentials']==998 and spi['actual_epoch_faults']==102 and spi['real_kernel_SPI']
        assert spi['kernel_count_high_byte_cleared'] and spi['minimum_SPI_read_gap']>=17
        assert faults['assembly_C_matcher_differentials']==1157 and faults['byte_epoch_fault_cases']==477 and faults['malformed_header_rejections']==27
        assert faults['output_atomic_on_interruption'] and faults['logical_epoch_faults_not_real_preempting_ISR']
        assert rows['cases']==paired_rows['cases']
        for v in (rows,paired_rows,generic_rows):
            assert v['assembly_checked_read'] and v['profiles']==14 and len(v['cases'])==len(v['baselines'])==22
            assert v['workspace_bytes']==324 and v['frame_token_bytes']==6 and v['new_static_SRAM_bytes']==0
            assert v['minimum_SPI_read_gap']>=17 and v['minimum_payload_write_gap']>=17
            assert v['active_raster_storage_unchanged'] and v['malformed_staging_rejections']==6
            assert v['deadline_rejection']['detected'] and not v['deadline_rejection']['ready'] and v['deadline_rejection']['limit']==124440
            assert not v['whole_game_preparation_deadline_verified']
        assert rows['direct_kernel_checked_read'] and paired_rows['direct_kernel_checked_read']
        for a,b in zip(old['cases'],rows['cases']):
            assert (a['match'],a['snapshot'])==(b['match'],b['snapshot'])
            assert b['rows']==144 and b['staged_bytes']==432 and b['clocks']<a['clocks']
        if compiler=='avr':assert all(a['clocks']>b['clocks'] for a,b in zip(generic_rows['cases'],old['cases']))
        assert sum(c['clocks']<=124440 for c in rows['cases'])==(6 if compiler=='avr' else 7)
        for match in (0,11,12):comparisons.append(dict(compiler=compiler,match=match,old=next(c['clocks'] for c in old['cases'] if c['match']==match),new=next(c['clocks'] for c in rows['cases'] if c['match']==match)))
        pair=report(ROOT/f'build/native-source-pair-video-{compiler}-v66/validation.json')
        owner=report(ROOT/f'build/native-source-pair-owner-{compiler}-v66/validation.json')
        metadata=report(ROOT/f'build/native-paired-metadata-{compiler}-v66/validation.json')
        assert pair['paired_cache'] and pair['cache_state_bytes']==42 and pair['atomic_command_cache_publication'] and pair['assembly_owner_check']
        assert pair['paired_cold_fill_cases']==28 and pair['malformed_pair_rejections']==15 and pair['wrong_front_buffer_rejections']==5
        assert pair['rejected_publications']==20 and pair['row_coordinator_differential_cases']==3584 and pair['differential_profiles']==14
        assert pair['row_coordinator_transfer_faults']==12 and pair['minimum_SPI_read_gap']>=17
        assert len(pair['cases'])==5 and [c['paired_source_slot'] for c in pair['cases']]==[0,1,0,1,0]
        assert all(c['field_clocks']==352833 and c['exact_video_sync_audio'] and c['old_front_sources_unchanged'] for c in pair['cases'])
        assert {c['owner'] for c in pair['old_front_failure_replays']}=={0,1}
        for c in pair['old_front_failure_replays']:
            assert c['cycles']==352833 and c['pixels']==46272 and all(c[k] for k in ('actual_partial_pixel_write','old_front_video_sync_audio_unchanged','failed_preparation_unpublished','dirty_recovery_verified','recovery_unpublished'))
        assert pair['deadline_rejection']['detected'] and not pair['deadline_rejection']['published']
        assert not pair['original_ROM_gameplay_pixels_verified'] and not pair['whole_game_preparation_deadline_verified'] and not pair['full_target_flash_and_SRAM_fit_verified']
        assert owner['owner_differentials']==5108 and owner['all_front_bytes'] and owner['assembly_owner_check'] and owner['new_static_SRAM_bytes']==0
        assert owner['current_owner_clocks'][0]<=owner['current_owner_clocks'][1]
        assert metadata['real_AVR_SPI'] and metadata['profiles']==14 and metadata['exact_logical_bytes']==106338 and metadata['maximum_segments']==5
        assert metadata['minimum_SPI_read_gap']>=17 and metadata['glyph_metadata_operands_unchanged'] and all(c['all_bytes_exact'] for c in metadata['cases'])
        for v in (generic,spi,faults,generic_rows,rows,paired_rows,pair,owner,metadata):
            assert v['component_only'] and not v['runtime_integrated'] and not v['ship_eligible']
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for p in (Path(__file__),ROOT/'docs/native_source_pair.md'):bind(p)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,previous_checkpoint='native-motion-verification-v65.json',
        release_sha256=prior['release_sha256'],allocated_layout='native-source-pair-allocated-v66',capacity=131072,minimum_free_bytes=534,
        paired_cache_actual_allocation_verified=True,paired_cache_ownership_component_implemented=True,
        atomic_command_cache_publication_verified=True,old_front_actual_raster_unchanged_after_private_failure_and_recovery=True,
        physical_IRQ_SPI_admission_verified=False,assembly_checked_SPI_read=True,assembly_pair_owner_check=True,assembly_paired_Push=True,
        checked_read_generic_backend_fuzz=2894,checked_read_real_SPI_differentials=998,exact_relocated_metadata_bytes_per_compiler=106338,
        foreground_stage_comparisons=comparisons,all_performance_critical_elements_in_assembly=False,full_native_frontend_integrated=False,
        whole_game_preparation_deadline_verified=False,field469_handoff_verified=False,whole_bout_pacing_verified=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,original_native_composited_fight_pixels_verified=False,
        independent_unseen_fuzz_source_catalog_coverage_verified=False,packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v66:',len(bindings),'bindings; paired cache/raster recovery + checked-read ASM; goal ACTIVE / INCOMPLETE')

if __name__=='__main__':main()
