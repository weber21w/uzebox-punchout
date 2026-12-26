#!/usr/bin/env python3
"""Audit assembly row coordination against C and actual raster scanout."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v59.json'
    output.write_text('{"passed":false,"status":"incomplete","ship_eligible":false}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        assert bindings.get(str(path.resolve()),actual)==actual,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for source,digest in value.get('source_bindings',{}).items():bind(Path(source),digest)
        return value
    previous=report(ROOT/'build/native-motion-verification-v58.json')
    video=[report(ROOT/'build'/name/'validation.json') for name in
        ('native-direct-push-isr-v59','native-direct-push-isr-gcc16-v59')]
    compilers=[]
    for value in video:
        assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
        assert value['assembly_row_coordinator'] and value['assembly_emitter'] and value['assembly_source_probe']
        assert not value['cold_C_reference_fallback'] and value['C_metadata_adapter']
        assert value['row_coordinator_differential_cases']==3584 and value['differential_profiles']==14
        assert [value[k] for k in ('differential_fast_cases','differential_cold_cases','differential_invalid_cases')]==[1489,647,1448]
        assert value['row_coordinator_transfer_faults']==8
        assert value['C_builds_and_publishes_commands'] and value['real_AVR_source_cache_and_ISR']
        assert value['actual_raster_workspace_reused'] and value['workspace_bytes']==448
        assert value['command_state_bytes']==50 and value['command_batch_bytes']==120
        assert value['allocated_SPI_image_bytes']==131072 and value['minimum_SPI_read_gap']>=16
        assert value['rejected_publications']==15 and value['atomic_publication_write_observations']==17
        assert value['base_pose_graphics_only'] and value['synthetic_upper_and_crowd'] and not value['blank_actor_entries']
        assert not value['original_ROM_gameplay_pixels_verified'] and not value['whole_game_preparation_deadline_verified']
        assert not value['full_target_flash_and_SRAM_fit_verified'] and len(value['cases'])==5
        for i,row in enumerate(value['cases']):
            assert row['field_clocks']==352833 and row['exact_video_sync_audio'] and row['hidden_seed_complete_source']
            assert row['C_builder_and_atomic_publication'] and row['preparation_includes_real_command_SPI_writes']
            assert row['workspace_reloaded_after_raster']==bool(i)
            assert row['per_function_clocks'] and 'PO_NativeDirectCommands_PushReference' not in row['per_function_clocks']
        assert value['cases'][2]['actual_masked_rows']==90 and value['cases'][2]['cache_pixel_write_bytes']==550
        assert value['cases'][1]['cache_pixel_write_bytes']==value['cases'][4]['cache_pixel_write_bytes']==0
        assert value['cases'][3]['wide'] and value['cases'][3]['KO'] and value['cases'][3]['PCM']
        deadline=value['deadline_rejection']
        assert deadline['detected'] and not deadline['published'] and deadline['limit']==124440 and deadline['clocks']>=124440
        compilers.append(dict(compiler=value['compiler'],stack_bytes=value['maximum_preparation_stack_bytes'],
            preparation_clocks=[r['preparation_clocks'] for r in value['cases']],deadline_rejection=deadline))
    assert compilers[0]['preparation_clocks']==[683460,125932,389112,247253,247252]
    assert compilers[1]['preparation_clocks']==[629145,125940,365003,235054,235055]
    segments=[]
    for match in range(14):
        layout=json.loads(bind(ROOT/f'build/native-source-cache-allocated-v57/fight-{match:02}.json'))
        assert len(layout['packed_records']['segments'])==1
        segments.append(dict(match=match,segments=1,bytes=layout['packed_records']['bytes']))
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',previous['release_sha256'])
    for path in (ROOT/'docs/native_direct_push.md',Path(__file__)):bind(path)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v58.json',release_sha256=previous['release_sha256'],
        assembly_row_coordinator=True,C_reference_retained=True,cold_C_coordinator_fallback=False,
        metadata_reader_classifier_still_C=True,all_performance_critical_elements_in_assembly=False,
        full_game_assembly_if_performance_requires=True,differential_profiles=14,
        differential_cases_per_compiler=3584,IO_event_faults_per_compiler=8,
        executed_ISR_fields_per_compiler=5,compilers=compilers,TR47_segment_audit=segments,
        full_native_frontend_integrated=False,full_target_flash_fit_verified=False,
        full_target_SRAM_and_stack_verified=False,field469_handoff_verified=False,
        whole_bout_pacing_verified=False,original_native_gameplay_pixels_verified=False,
        whole_game_preparation_deadline_verified=False,packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v59:',len(bindings),'bindings; assembly row coordinator; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
