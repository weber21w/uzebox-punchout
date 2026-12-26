#!/usr/bin/env python3
"""Audit real native command preparation, assembly hot paths and scanout."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v58.json'
    output.write_text('{"passed":false,"status":"incomplete","ship_eligible":false}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        assert bindings.get(str(path.resolve()),actual)==actual,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for source,digest in value.get('source_bindings',{}).items():bind(Path(source),digest)
        return value
    previous=report(ROOT/'build/native-motion-verification-v57.json')
    host=report(ROOT/'build/native-direct-commands-host-v58/validation.json')
    assert host['profiles']==14 and host['source_records']==38053 and host['fields']==272
    assert host['retained_last_replacement'] and host['actor_prefetch_skew_verified'] and host['hidden_full_seed_verified']
    assert host['interrupted_transfer_faults_and_recoveries']==1725 and host['malformed_API_rejections']==31
    assert host['conversion_cases']==20000 and host['conversion_accepted']==402
    assert host['batch_capacities']==[10,20,120,250]
    video=[report(ROOT/'build'/name/'validation.json') for name in
        ('native-direct-command-isr-v58','native-direct-command-isr-gcc16-v58')]
    summaries=[]
    for value in video:
        assert value['component_only'] and not value['ship_eligible'] and not value['runtime_integrated']
        assert value['C_builds_and_publishes_commands'] and value['real_AVR_source_cache_and_ISR']
        assert value['actual_raster_workspace_reused'] and value['workspace_bytes']==448
        assert value['command_state_bytes']==50 and value['command_batch_bytes']==120
        assert value['assembly_emitter'] and value['assembly_emitter_cases']==325
        assert value['assembly_source_probe'] and value['assembly_source_probe_cases']==38053
        assert value['assembly_source_probe_differential_cases']==18
        assert value['rejected_publications']==15 and value['atomic_publication_write_observations']==17
        assert value['allocated_SPI_image_bytes']==131072 and value['minimum_SPI_read_gap']>=16
        assert value['base_pose_graphics_only'] and value['synthetic_upper_and_crowd'] and not value['blank_actor_entries']
        assert not value['original_ROM_gameplay_pixels_verified'] and not value['whole_game_preparation_deadline_verified']
        assert not value['full_target_flash_and_SRAM_fit_verified'] and len(value['cases'])==5
        for i,row in enumerate(value['cases']):
            assert row['field_clocks']==352833 and row['exact_video_sync_audio'] and row['hidden_seed_complete_source']
            assert row['C_builder_and_atomic_publication'] and row['preparation_includes_real_command_SPI_writes']
            assert row['workspace_reloaded_after_raster']==bool(i)
            assert row['preparation_clocks']>124440 and row['per_function_clocks'] and row['per_API_clocks']
        assert value['cases'][2]['actual_masked_rows']==90 and value['cases'][2]['cache_pixel_write_bytes']==550
        assert value['cases'][1]['cache_pixel_write_bytes']==value['cases'][4]['cache_pixel_write_bytes']==0
        assert value['cases'][3]['wide'] and value['cases'][3]['KO'] and value['cases'][3]['PCM']
        deadline=value['deadline_rejection']
        assert deadline['detected'] and not deadline['published'] and deadline['limit']==124440 and deadline['clocks']>=124440
        summaries.append(dict(compiler=value['compiler'],stack_bytes=value['maximum_preparation_stack_bytes'],
            preparation_clocks=[r['preparation_clocks'] for r in value['cases']],deadline_rejection=deadline))
    assert summaries[0]['preparation_clocks']==[700358,152142,405380,265543,265542]
    assert summaries[1]['preparation_clocks']==[632558,134262,367352,238336,238337]
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',previous['release_sha256'])
    for path in (ROOT/'docs/native_direct_commands.md',Path(__file__)):bind(path)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v57.json',release_sha256=previous['release_sha256'],
        real_native_command_builder=True,atomic_publication_component_verified=True,
        assembly_hot_paths=['raster','SPI payload writer','command emitter','retained-source probe'],
        all_performance_critical_elements_in_assembly=False,full_game_assembly_if_performance_requires=True,
        host_source_records=38053,host_command_fields=272,constructor_fuzz_cases=20000,
        interrupted_transfer_recoveries=1725,emitter_AVR_cases_per_compiler=325,
        assembly_source_probe_cases_per_compiler=38053,executed_ISR_fields_per_compiler=5,
        compilers=summaries,full_native_frontend_integrated=False,full_target_flash_fit_verified=False,
        full_target_SRAM_and_stack_verified=False,field469_handoff_verified=False,
        whole_bout_pacing_verified=False,original_native_gameplay_pixels_verified=False,
        whole_game_preparation_deadline_verified=False,packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v58:',len(bindings),'bindings; AVR command preparation/assembly paths; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
