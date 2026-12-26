#!/usr/bin/env python3
"""Bind the assembly matcher, actual staging, raster bound and FG64 candidate."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-motion-verification-v64.json';bindings={}
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    def bind(path,expected=None):
        data=path.read_bytes();digest=hashlib.sha256(data).hexdigest()
        assert expected is None or digest==expected,path
        assert bindings.get(str(path.resolve()),digest)==digest,path
        bindings[str(path.resolve())]=digest;return data
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for p,h in value['source_bindings'].items():bind(Path(p),h)
        return value
    prior=report(ROOT/'build/native-motion-verification-v63.json')
    comparisons=[]
    for compiler in ('avr','gcc16'):
        vector=report(ROOT/f'build/native-foreground-matcher-{compiler}-v64/validation.json')
        faults=report(ROOT/f'build/native-foreground-matcher-faults-{compiler}-v64/validation.json')
        rows=report(ROOT/f'build/native-foreground-rows-matcher-{compiler}-v64/validation.json')
        baseline=report(ROOT/f'build/native-foreground-rows-{compiler}-v63/validation.json')
        assert vector['assembly_matching'] and not vector['matching_lookup_still_C']
        assert vector['checked_IO_and_final_commit_still_C']
        assert vector['vector_SPI_queries']==168 and vector['profiles']==14
        assert vector['host_vector_queries']==13008 and vector['host_single_equivalences']==104064
        assert vector['decoder_differentials']==4615 and vector['decoder_clocks'][0]==22921730
        assert vector['vector_SPI_clocks']<vector['reference_vector_SPI_clocks']
        assert faults['assembly_C_matcher_differentials']==1116 and faults['byte_epoch_fault_cases']==436
        assert faults['output_atomic_on_interruption'] and faults['logical_epoch_faults_not_real_preempting_ISR']
        assert max(c['key_bytes'] for c in faults['cases'])==249
        assert rows['assembly_matching'] and rows['checked_IO_and_coordinator_still_C']
        assert rows['profiles']==14 and len(rows['cases'])==22
        assert {c['match'] for c in rows['cases']}==set(range(14))
        assert rows['new_static_SRAM_bytes']==0 and rows['workspace_bytes']==324
        assert rows['frame_token_bytes']==6 and rows['active_raster_storage_unchanged']
        assert rows['malformed_staging_rejections']==6
        assert rows['deadline_rejection']['detected'] and not rows['deadline_rejection']['ready']
        assert rows['deadline_rejection']['private_bytes_written']==198
        assert rows['deadline_rejection']['limit']==124440
        assert not rows['whole_game_preparation_deadline_verified']
        for a,b in zip(baseline['cases'],rows['cases']):
            assert (a['match'],a['snapshot'])==(b['match'],b['snapshot'])
            assert b['rows']==144 and b['staged_bytes']==432 and 124440<b['clocks']<a['clocks']
            comparisons.append(dict(compiler=compiler,match=b['match'],snapshot=b['snapshot'],
                old_clocks=a['clocks'],new_clocks=b['clocks']))
        for v in (vector,faults,rows):
            assert v['component_only'] and not v['runtime_integrated'] and not v['ship_eligible']
            assert v['minimum_SPI_read_gap']>=17
        assert rows['minimum_payload_write_gap']>=17
    raster=report(ROOT/'build/native-masked-budget-v64/validation.json')
    assert raster['analysis_only'] and raster['not_a_general_impossibility_proof']
    assert [c['two_clock_operations_required'] for c in raster['cases']]==[197,197]
    assert [c['two_clock_slots_available'] for c in raster['cases']]==[179,181]
    assert all(not c['necessary_slot_test_passes'] for c in raster['cases'])
    candidate=report(ROOT/'build/native-predecoded-vectors-v64/validation.json')
    assert candidate['candidate_only'] and candidate['format']=='FG64'
    assert candidate['groups']==1605 and candidate['selection_equivalences']==2966040
    assert candidate['profiles']==14 and candidate['vector_bytes']==25
    assert candidate['keys_and_hash_chains_unchanged'] and not candidate['graphics_assets_changed']
    assert candidate['minimum_aggregate_free_bytes']==3990
    assert candidate['minimum_aggregate_free_after_second_cache']==534
    assert not candidate['whole_SPI_image_allocation_verified'] and not candidate['AVR_decoder_implemented']
    assert not candidate['CPU_savings_verified'] and not candidate['runtime_integrated'] and not candidate['ship_eligible']
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_foreground_matcher.md'):bind(path)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v63.json',release_sha256=prior['release_sha256'],
        allocated_layout=prior['allocated_layout'],capacity=131072,minimum_free_bytes=4670,
        assembly_foreground_matching=True,checked_IO_and_final_commit_still_C=True,
        actual_AVR_interval_staging_fields_per_compiler=22,interval_comparisons=comparisons,
        matcher_fault_differentials_per_compiler=1116,byte_epoch_faults_per_compiler=436,
        full22_masked_current_schedule_fails_slot_bound=True,predecoded_candidate_selection_equivalences=2966040,
        predecoded_candidate_allocated=False,predecoded_runtime_implemented=False,
        all_performance_critical_elements_in_assembly=False,full_native_frontend_integrated=False,
        source_preparation_alone_exceeds_optimistic_budget=True,
        whole_game_preparation_deadline_verified=False,field469_handoff_verified=False,
        whole_bout_pacing_verified=False,full_target_flash_fit_verified=False,
        full_target_SRAM_and_stack_verified=False,original_native_composited_fight_pixels_verified=False,
        real_preempting_IRQ_SPI_admission_verified=False,independent_unseen_fuzz_source_catalog_coverage_verified=False,
        packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v64:',len(bindings),'bindings; assembly matcher / SPI staging; goal ACTIVE / INCOMPLETE')

if __name__=='__main__':main()
