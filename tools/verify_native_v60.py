#!/usr/bin/env python3
"""Audit native assembly record description, fallback and real scanout."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v60.json'
    output.write_text('{"passed":false,"status":"incomplete","ship_eligible":false}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        assert bindings.get(str(path.resolve()),actual)==actual,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for source,digest in value.get('source_bindings',{}).items():bind(Path(source),digest)
        return value
    previous=report(ROOT/'build/native-motion-verification-v59.json')
    units=[report(ROOT/'build'/n/'validation.json') for n in
        ('native-record-describe-avr-v60','native-record-describe-avr-gcc16-v60')]
    videos=[report(ROOT/'build'/n/'validation.json') for n in
        ('native-record-describe-isr-v60','native-record-describe-isr-gcc16-v60')]
    for value in units:
        assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
        assert value['real_record_differentials']==38053 and value['profiles']==14
        assert value['synthetic_window_cases']==1016 and value['window_codes']==254
        assert value['fallback_differentials']==258 and value['malformed_and_API_cases']==19
        assert value['epoch_corruption_fault_cases']==4 and value['native_completed_SPI_reads']
        assert value['SPI_writes']==0 and value['minimum_SPI_read_gap']>=16
        for row in value['per_profile_timings'].values():assert row['assembly_clocks']<row['C_clocks']
    summaries=[]
    for value in videos:
        assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
        assert value['assembly_row_coordinator'] and value['assembly_emitter'] and value['assembly_source_probe']
        assert not value['cold_C_reference_fallback'] and value['C_metadata_adapter']
        assert value['row_coordinator_differential_cases']==3584 and value['differential_profiles']==14
        assert [value[k] for k in ('differential_fast_cases','differential_cold_cases','differential_invalid_cases')]==[1489,647,1448]
        assert value['row_coordinator_transfer_faults']==8 and value['C_builds_and_publishes_commands']
        assert value['real_AVR_source_cache_and_ISR'] and value['actual_raster_workspace_reused']
        assert value['workspace_bytes']==448 and value['command_state_bytes']==50 and value['command_batch_bytes']==120
        assert value['allocated_SPI_image_bytes']==131072 and value['minimum_SPI_read_gap']>=16
        assert value['rejected_publications']==15 and value['atomic_publication_write_observations']==17
        assert value['base_pose_graphics_only'] and value['synthetic_upper_and_crowd'] and not value['blank_actor_entries']
        assert not value['original_ROM_gameplay_pixels_verified'] and not value['whole_game_preparation_deadline_verified']
        assert not value['full_target_flash_and_SRAM_fit_verified'] and len(value['cases'])==5
        for i,row in enumerate(value['cases']):
            assert row['field_clocks']==352833 and row['exact_video_sync_audio'] and row['hidden_seed_complete_source']
            assert row['C_builder_and_atomic_publication'] and row['preparation_includes_real_command_SPI_writes']
            assert row['workspace_reloaded_after_raster']==bool(i)
            assert 'PO_NativeDirectRecords_DescribeReference' not in row['per_function_clocks']
        assert value['cases'][2]['actual_masked_rows']==90 and value['cases'][2]['cache_pixel_write_bytes']==550
        assert value['cases'][1]['cache_pixel_write_bytes']==value['cases'][4]['cache_pixel_write_bytes']==0
        deadline=value['deadline_rejection']
        assert deadline['detected'] and not deadline['published'] and deadline['limit']==124440 and deadline['clocks']>=124440
        summaries.append(dict(compiler=value['compiler'],stack_bytes=value['maximum_preparation_stack_bytes'],
            preparation_clocks=[r['preparation_clocks'] for r in value['cases']],deadline_rejection=deadline))
    assert summaries[0]['preparation_clocks']==[584494,125932,330382,210195,210194]
    assert summaries[1]['preparation_clocks']==[542654,125953,313460,202477,202478]
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',previous['release_sha256'])
    for path in (ROOT/'docs/native_record_describe.md',Path(__file__)):bind(path)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v59.json',release_sha256=previous['release_sha256'],
        native_SPI_record_descriptor_in_assembly=True,all_current_game_record_layouts_take_assembly=True,
        generic_C_fallback_retained=True,window_table_flash_bytes=508,new_record_static_SRAM_bytes=0,
        record_differentials_per_compiler=38053,synthetic_window_cases_per_compiler=1016,
        fallback_differentials_per_compiler=258,malformed_and_API_cases_per_compiler=19,
        epoch_corruption_cases_per_compiler=4,executed_ISR_fields_per_compiler=5,compilers=summaries,
        all_performance_critical_elements_in_assembly=False,full_game_assembly_if_performance_requires=True,
        full_native_frontend_integrated=False,full_target_flash_fit_verified=False,
        full_target_SRAM_and_stack_verified=False,field469_handoff_verified=False,
        whole_bout_pacing_verified=False,original_native_gameplay_pixels_verified=False,
        whole_game_preparation_deadline_verified=False,packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v60:',len(bindings),'bindings; native assembly record descriptions; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
