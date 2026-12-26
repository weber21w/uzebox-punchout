#!/usr/bin/env python3
"""Audit allocated sources, fault recovery and cache/raster component handoff."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v57.json'
    output.write_text('{"passed":false,"status":"incomplete","ship_eligible":false}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        assert bindings.get(str(path.resolve()),actual)==actual,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for source,digest in value.get('source_bindings',{}).items():bind(Path(source),digest)
        return value
    previous=report(ROOT/'build/native-motion-verification-v56.json')
    allocation=report(ROOT/'build/native-source-cache-allocated-v57/validation.json')
    assert allocation['image_ABI']=='PN52' and allocation['source_cache']=='SC57'
    assert allocation['command_stride']==10 and allocation['source_slots']==144
    assert allocation['metadata_operands_unchanged'] and allocation['retained_ROM_graphics_and_audio']
    assert allocation['minimum_free_bytes']==1308 and len(allocation['cases'])==14
    for case in allocation['cases']:
        assert len(bind(ROOT/f"build/native-source-cache-allocated-v57/fight-{case['match']:02}.bin",case['sha256']))==131072
    cache=[report(ROOT/'build'/name/'validation.json') for name in
        ('native-source-cache-avr-v57','native-source-cache-avr-gcc16-v57')]
    for value in cache:
        assert value['component_only'] and not value['ship_eligible'] and not value['runtime_integrated']
        assert value['host_source_records']==38053 and value['host_source_fields']==272 and value['host_hot_hits']==38053
        assert value['partial_write_faults_and_recoveries']==954 and value['read_faults_and_recoveries']==42
        assert value['malformed_layout_rejections']==14
        assert value['real_kernel_SPI_reads_and_writes'] and value['completed_transfer_model']
        assert value['minimum_SPI_read_gap']>=16 and value['minimum_payload_write_gap']>=16
        assert value['general_writer_AVR_cases']==510 and value['general_writer_range_rejections']==4
        assert value['AVR_profiles']==14 and len(value['field_timings'])==42
        assert value['cache_state_bytes']==20 and value['workspace_bytes']==448 and value['new_cache_static_SRAM_bytes']==0
        assert not value['whole_game_preparation_deadline_verified'] and not value['front_publication_implemented']
        deadline=value['deadline_rejection'];assert deadline['detected'] and not deadline['ready']
        assert deadline['limit']==124440 and deadline['clocks']>=deadline['limit'] and deadline['completed_sources']<144
        for row in value['field_timings']:
            if row['field']=='hot':assert row['persisted_bytes']==0
        assert max(r['clocks'] for r in value['field_timings'] if r['field']=='cold')>deadline['limit']
    video=report(ROOT/'build/native-cached-isr-check-v57/validation.json')
    assert video['real_AVR_source_cache_and_ISR'] and video['actual_raster_workspace_reused']
    assert video['allocated_SPI_image_bytes']==131072 and video['workspace_bytes']==448
    assert video['real_kernel_command_writes'] and video['minimum_SPI_read_gap']>=16
    assert video['base_pose_graphics_only'] and video['blank_actor_entries'] and video['synthetic_upper_and_crowd']
    assert video['driver_builds_and_publishes_commands'] and not video['runtime_integrated']
    assert not video['original_ROM_gameplay_pixels_verified'] and not video['whole_game_preparation_deadline_verified']
    assert not video['full_target_flash_and_SRAM_fit_verified'] and len(video['cases'])==5
    for i,row in enumerate(video['cases']):
        assert row['field_clocks']==352833 and row['exact_video_sync_audio']
        assert row['hidden_seed_complete_source']
        assert row['preparation_includes_real_command_SPI_writes'] and row['driver_publication_outside_deadline']
        assert row['workspace_reloaded_after_raster']==bool(i)
    changed=video['cases'][2]
    assert changed['source_kind_rows']['2']==90 and changed['hard_sources']-changed['retained_hits']==25
    assert changed['preparation_clocks']==137023 and changed['preparation_clocks']>124440
    assert video['cases'][3]['PCM'] and video['cases'][3]['KO'] and video['cases'][3]['wide']
    for row in (video['cases'][1],video['cases'][4]):
        assert row['hard_sources']==row['retained_hits'] and row['cache_write_bytes']==0
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',previous['release_sha256'])
    for path in (ROOT/'docs/native_source_cache.md',Path(__file__)):bind(path)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v56.json',release_sha256=previous['release_sha256'],
        allocated_source_cache=dict(images=14,capacity_bytes=131072,slots=144,minimum_free_bytes=1308,
            state_bytes=20,workspace_bytes=448,graphics_ROM_audio_retained=True),
        source_cache_tests=[{k:v[k] for k in ('compiler','host_source_records','host_source_fields',
            'partial_write_faults_and_recoveries','read_faults_and_recoveries','general_writer_AVR_cases',
            'maximum_component_stack_bytes','linked_test_text_bytes','deadline_rejection')} for v in cache],
        source_cache_and_ISR=dict(fields=5,field_clocks=352833,video_sync_audio_exact=True,
            real_SPI_commands=True,actual_raster_workspace_reused=True,blank_actors=True,
            synthetic_upper_and_crowd=True,driver_publication_outside_deadline=True,
            changed_25_source_preparation_clocks=changed['preparation_clocks']),
        full_native_frontend_integrated=False,full_target_flash_fit_verified=False,
        full_target_SRAM_and_stack_verified=False,field469_handoff_verified=False,
        whole_bout_pacing_verified=False,original_native_gameplay_pixels_verified=False,
        whole_game_preparation_deadline_verified=False,packaging_requirement=previous['packaging_requirement'],
        source_bindings=bindings)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v57:',len(bindings),'bindings; allocated cache/raster component; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
