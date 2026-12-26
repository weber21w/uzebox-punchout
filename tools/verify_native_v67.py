#!/usr/bin/env python3
"""Bind exact-input foreground reuse, measured policy variants and ROM replay."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-motion-verification-v67.json';bindings={}
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or h==expected,path
        assert bindings.get(str(path.resolve()),h)==h,path
        bindings[str(path.resolve())]=h;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for p,h in v['source_bindings'].items():bind(Path(p),h)
        return v
    prior=report(ROOT/'build/native-motion-verification-v66.json')
    allocation=report(ROOT/'build/native-foreground-cache-allocated-v67/validation.json')
    assert allocation['foreground_cache']=='FC67' and allocation['source_pair']=='DP66' and allocation['foreground_index']=='FG64'
    assert allocation['profiles']==14 and allocation['capacity']==131072 and allocation['minimum_free_bytes']==485
    assert allocation['new_allocated_bytes']==49 and allocation['reused_extension_bytes']==212
    assert allocation['original_ROM_graphics_audio_and_metadata_unchanged'] and allocation['cache_initially_invalid']
    comparisons=[]
    for cc in ('avr','gcc16'):
        old=report(ROOT/f'build/native-paired-foreground-rows-{cc}-v66/validation.json')
        rows=report(ROOT/f'build/native-cached-foreground-rows-{cc}-v67/validation.json')
        check=report(ROOT/f'build/native-foreground-cache-check-{cc}-v67/validation.json')
        faults=report(ROOT/f'build/native-foreground-cache-faults-{cc}-v67/validation.json')
        assert rows['profiles']==14 and len(rows['cases'])==len(rows['baselines'])==len(rows['exact_input_cache_hits'])==22
        assert rows['exact_input_cache'] and rows['assembly_snapshot_comparison'] and rows['additional_static_SRAM_bytes']==0
        assert rows['workspace_bytes']==324 and rows['frame_token_bytes']==6 and rows['new_SPI_allocated_bytes']==49
        assert rows['minimum_SPI_read_gap']>=17 and rows['minimum_payload_write_gap']>=17 and rows['active_raster_storage_unchanged']
        assert rows['deadline_rejection']['detected'] and not rows['deadline_rejection']['ready'] and rows['malformed_staging_rejections']==6
        assert not rows['whole_game_preparation_deadline_verified']
        for a,b,h in zip(old['cases'],rows['cases'],rows['exact_input_cache_hits']):
            assert (a['match'],a['snapshot'])==(b['match'],b['snapshot'])==(h['match'],h['snapshot'])
            assert b['rows']==144 and b['staged_bytes']==432 and b['clocks']>a['clocks']
            assert b['exact_input_hit_clocks']==h['clocks']<a['clocks'] and h['clocks']<124440
            assert h['table_bytes_written']==0 and h['epoch_changed'] and h['IRQ_workspace_overwritten']
        assert check['cases']==5164 and check['accepted']==2007 and check['every_snapshot_byte_and_bit_tested'] and check['all_configuration_seams_tested']
        assert check['input_and_ABI_guards_verified'] and check['new_static_SRAM_bytes']==0 and check['ASM_clocks']<check['C_clocks']
        assert len(faults['cases'])==10 and faults['malformed_headers']==11 and faults['mutated_input_cases']==7
        assert faults['partial_private_table_write_exercised'] and faults['invalidate_before_table_write'] and faults['commit_after_complete_snapshot'] and faults['exact_snapshot_compared']
        assert not faults['concurrent_ISR_SPI_theft_verified']
        for c in faults['cases']:assert c['rejected'] and c['unrelated_SPI_unchanged'] and c['exact_table_recovered']
        base=report(ROOT/f'build/native-source-pair-video-{cc}-v66/validation.json')
        retained=report(ROOT/f'build/native-retained-source-video-{cc}-v67/validation.json')
        flat=report(ROOT/f'build/native-flat-source-video-{cc}-v67/validation.json')
        probe=report(ROOT/f'build/native-flat-probe-{cc}-v67/validation.json')
        assert probe['cases']==6500 and probe['post_pin_epoch_faults']==237 and probe['colliding_IDs']==144
        assert probe['all160_tombstones_tested'] and probe['lookup_bounded_160'] and probe['ABI_and_guards_verified'] and probe['work_bytes']==448
        assert probe['additional_static_bytes']==0 and probe['ASM_clocks']<probe['C_clocks']
        for variant in (retained,flat):
            assert variant['all_nonzero_sources_retained'] and variant['no_direct_literal_planning_in_Push'] and variant['paired_cache']
            assert variant['row_coordinator_differential_cases']==3584 and variant['row_coordinator_transfer_faults']==12
            assert variant['paired_cold_fill_cases']==28 and variant['malformed_pair_rejections']==15 and variant['wrong_front_buffer_rejections']==5
            assert len(variant['cases'])==5 and [c['paired_source_slot'] for c in variant['cases']]==[0,1,0,1,0]
            assert variant['workspace_bytes']==448 and variant['cache_state_bytes']==42 and variant['command_state_bytes']==50
            for c in variant['cases']:
                assert c['field_clocks']==352833 and c['exact_video_sync_audio'] and c['old_front_sources_unchanged'] and c['actual_masked_rows']==0
            for c in variant['old_front_failure_replays']:
                assert c['cycles']==352833 and c['pixels']==46272 and c['actual_partial_pixel_write'] and c['old_front_video_sync_audio_unchanged'] and c['dirty_recovery_verified']
            assert variant['cases'][4]['preparation_clocks']<base['cases'][4]['preparation_clocks']
            assert variant['cases'][2]['preparation_clocks']>base['cases'][2]['preparation_clocks']
            assert variant['deadline_rejection']['detected'] and not variant['deadline_rejection']['published']
            assert not variant['whole_game_preparation_deadline_verified'] and not variant['original_ROM_gameplay_pixels_verified']
        assert flat['flat_source_index'] and flat['hash_index_bytes']==160
        for v in (rows,check,faults,retained,flat,probe):
            assert v['component_only'] and not v['runtime_integrated'] and not v['ship_eligible']
        a=next(c for c in old['cases'] if c['match']==11);b=next(c for c in rows['cases'] if c['match']==11)
        comparisons.append(dict(compiler=cc,match=11,previous_full=a['clocks'],new_cold=b['clocks'],exact_input_hit=b['exact_input_hit_clocks'],
            previous_warm_commands=base['cases'][4]['preparation_clocks'],retained_warm_commands=retained['cases'][4]['preparation_clocks'],
            flat_warm_commands=flat['cases'][4]['preparation_clocks'],retained_cold_pose_regression=True,flat_cold_pose_regression=True))
    core=report(ROOT/'build/native-cached-layout-core-v67/validation.json')
    assert core['FC67_candidate_images'] and core['original_ROM_executed'] and core['real_seed_reader_integrated']
    assert core['production_sparse_ROM_reader'] and core['resident_ROM_reads'] and not core['full_ROM_read_fallback']
    assert core['frontend_is_host_test_only'] and not core['AVR_full_target_verified'] and not core['exact_foreground_cache_executed']
    assert not core['mid_bout_resynchronization'] and not core['invincible'] and core['Mac_shadow_bytes_per_update']==211
    assert core['working_and_display_OAM_compared'] and len(core['cases'])==28 and core['matching_updates']==7168
    assert {c['match'] for c in core['cases']}==set(range(14))
    assert all(c['first_difference'] is None and c['matching_updates']==c['requested_updates']==256 for c in core['cases'])
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for p in (Path(__file__),ROOT/'docs/native_foreground_cache.md'):bind(p)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,previous_checkpoint='native-motion-verification-v66.json',
        release_sha256=prior['release_sha256'],allocated_layout='native-foreground-cache-allocated-v67',capacity=131072,minimum_free_bytes=485,
        exact_input_foreground_cache_implemented=True,exact_comparison_in_assembly=True,new_static_SRAM_bytes=0,new_SPI_allocation_bytes=49,
        sampled_fields=22,snapshot_differentials_per_compiler=5164,flat_probe_differentials_per_compiler=6500,
        stale_or_partial_table_reuse_rejected=True,fresh_ROM_core_OAM_PPU_updates=7168,
        full_source_retention_selected=False,flat_index_selected=False,cold_source_policy_regressions_measured=True,
        comparisons=comparisons,all_performance_critical_elements_in_assembly=False,full_native_frontend_integrated=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,physical_IRQ_SPI_admission_verified=False,
        field469_handoff_verified=False,whole_bout_pacing_verified=False,whole_game_preparation_deadline_verified=False,
        original_native_composited_fight_pixels_verified=False,independent_unseen_fuzz_source_catalog_coverage_verified=False,
        packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    output.write_text(json.dumps(result,indent=2)+'\n');print('PASS v67:',len(bindings),'bindings; exact-input reuse + fault recovery + fresh ROM replay; goal ACTIVE / INCOMPLETE')
if __name__=='__main__':main()
