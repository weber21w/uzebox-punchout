#!/usr/bin/env python3
"""Bind exact incremental rows, original-input sequences and fault recovery."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-motion-verification-v68.json';bindings={}
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        assert bindings.get(str(path.resolve()),actual)==actual,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for p,h in v['source_bindings'].items():bind(Path(p),h)
        return v
    prior=report(ROOT/'build/native-motion-verification-v67.json')
    allocation=report(ROOT/'build/native-foreground-cache-allocated-v67/validation.json')
    assert allocation['capacity']==131072 and allocation['profiles']==14 and allocation['minimum_free_bytes']==485
    comparisons=[]
    for cc in ('avr','gcc16'):
        mark=report(ROOT/f'build/native-foreground-delta-mark-{cc}-v68/validation.json')
        rows=report(ROOT/f'build/native-delta-foreground-rows-{cc}-v68/validation.json')
        sequence=report(ROOT/f'build/native-foreground-delta-sequence-{cc}-v68/validation.json')
        faults=report(ROOT/f'build/native-foreground-delta-faults-{cc}-v68/validation.json')
        assert mark['cases']==3548 and mark['accepted']==2321 and mark['changed_bitmaps']==1023
        assert mark['bank_cases']==4352 and mark['bank_accepted']==4175 and mark['popcount_cases']==4352
        assert mark['popcount_zero_full_and_each_bit'] and mark['all256_Y_values_and_both_heights']
        assert mark['X_clipping_edges'] and mark['independent_python_oracle'] and mark['ABI_and_guards_verified']
        assert mark['saved_register_bytes']==2 and mark['new_static_SRAM_bytes']==0
        assert mark['ASM_clocks']<mark['C_clocks'] and mark['bank_ASM_clocks']<mark['bank_C_clocks'] and mark['popcount_ASM_clocks']<mark['popcount_C_clocks']
        assert rows['incremental_foreground'] and rows['small_capacity_full_fallback'] and rows['exact_input_cache']
        assert rows['workspace_bytes']==342 and rows['frame_token_bytes']==6 and rows['additional_static_SRAM_bytes']==0
        assert rows['profiles']==14 and len(rows['cases'])==len(rows['baselines'])==len(rows['exact_input_cache_hits'])==22
        assert rows['minimum_SPI_read_gap']>=17 and rows['minimum_payload_write_gap']>=17
        assert rows['deadline_rejection']['detected'] and not rows['deadline_rejection']['ready'] and rows['malformed_staging_rejections']==6
        assert not rows['whole_game_preparation_deadline_verified']
        for c,h in zip(rows['cases'],rows['exact_input_cache_hits']):
            assert (c['match'],c['snapshot'])==(h['match'],h['snapshot'])
            assert c['rows']==144 and c['staged_bytes']==432 and c['exact_input_hit_clocks']==h['clocks']<124440
            assert h['table_bytes_written']==0 and h['epoch_changed'] and h['IRQ_workspace_overwritten']
        assert sequence['profiles']==14 and sequence['fields']==1792 and sequence['changed_fields']==659
        assert sequence['original_ROM_display_inputs'] and sequence['expected_from_legacy_FG62_scalar']
        assert sequence['all432_bytes_compared_per_field'] and sequence['exact_changed_row_write_set_verified']
        assert sequence['unchanged_SPI_and_OAM_verified'] and sequence['IRQ_work_overwrite_and_epoch_wrap']
        assert sequence['new_SPI_allocation_bytes']==sequence['new_static_SRAM_bytes']==0 and sequence['workspace_bytes']==342
        assert sequence['full_fallback_comparisons']==140 and sequence['minimum_SPI_read_gap']>=17 and sequence['minimum_payload_write_gap']>=17
        assert not sequence['whole_game_preparation_deadline_verified'] and not sequence['whole_bout_pacing_verified']
        fields=[f for c in sequence['cases'] for f in c['fields']]
        assert len(sequence['cases'])==28 and {c['match'] for c in sequence['cases']}==set(range(14))
        assert all(len(c['fields'])==64 for c in sequence['cases'])
        hits=[f for f in fields if not f['input_changed']]
        metadata=[f for f in fields if f['input_changed'] and f['patched_rows']==0]
        partial=[f for f in fields if 0<f['patched_rows']<144]
        full=[f for f in fields if f['patched_rows']==144]
        assert (len(hits),len(metadata),len(partial),len(full))==(1133,269,45,345)
        assert all(f['clocks']<=124440 for f in [*hits,*metadata,*partial])
        assert all(f['clocks']>124440 for f in full)
        assert len(faults['cases'])==10 and faults['incremental_partial_write_exercised'] and faults['workspace_bytes']==342
        assert faults['partial_private_table_write_exercised'] and faults['invalidate_before_table_write'] and faults['commit_after_complete_snapshot']
        assert faults['malformed_headers']==11 and faults['mutated_input_cases']==7 and not faults['concurrent_ISR_SPI_theft_verified']
        assert all(c['rejected'] and c['unrelated_SPI_unchanged'] and c['exact_table_recovered'] for c in faults['cases'])
        for v in (mark,rows,sequence,faults):assert v['component_only'] and not v['runtime_integrated'] and not v['ship_eligible']
        def limits(v):return dict(count=len(v),minimum=min(f['clocks'] for f in v),maximum=max(f['clocks'] for f in v))
        comparisons.append(dict(compiler=cc,hits=limits(hits),snapshot_only=limits(metadata),partial=limits(partial),full=limits(full),
            maximum_component_stack_bytes=sequence['maximum_component_stack_bytes'],linked_component_test_text_bytes=len(bind(ROOT/f'build/native-delta-foreground-rows-{cc}-v68/rows.bin')),foreground_stages_within_optimistic_allowance=1447,
            foreground_stages_exceeding_optimistic_allowance=345,full_fallback_comparisons=140))
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_foreground_delta.md'):bind(path)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,previous_checkpoint='native-motion-verification-v67.json',
        release_sha256=prior['release_sha256'],allocated_layout='native-foreground-cache-allocated-v67',capacity=131072,minimum_free_bytes=485,
        incremental_foreground_implemented=True,assembly_changed_sprite_and_bank_coverage=True,assembly_row_bitmap_count=True,
        source_foreground_scroll_and_unused_bank_dependencies_verified=True,workspace_bytes=342,new_static_SRAM_bytes=0,new_SPI_allocation_bytes=0,
        corrected_fixture_OAM_workspace_separation=True,prior_interval_fixture_OAM_guard_overlap_acknowledged=True,
        consecutive_captured_ROM_fields_per_compiler=1792,complete_table_bytes_compared_per_field=432,
        small_work_fallback_comparisons_per_compiler=140,comparisons=comparisons,
        all_performance_critical_elements_in_assembly=False,full_native_frontend_integrated=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,physical_IRQ_SPI_admission_verified=False,
        field469_handoff_verified=False,whole_bout_pacing_verified=False,whole_game_preparation_deadline_verified=False,
        original_native_composited_fight_pixels_verified=False,independent_unseen_fuzz_source_catalog_coverage_verified=False,
        packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v68:',len(bindings),'bindings; incremental rows + ROM-captured sequences + fault recovery; goal ACTIVE / INCOMPLETE')
if __name__=='__main__':main()
