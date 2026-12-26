#!/usr/bin/env python3
"""Bind ASM preparation gains and full sampled pixels without weakening gates."""
import hashlib,json
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v73.json';bindings={}
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        assert bindings.get(str(path.resolve()),actual)==actual,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path,expected=True):
        value=json.loads(bind(path));assert value['passed']==expected,path
        for p,h in value['source_bindings'].items():bind(Path(p),h)
        return value
    prior=report(ROOT/'build/native-motion-verification-v72.json')
    host=report(ROOT/'build/native-physical-fight-rows-host-v73/validation.json')
    assert host['rows']==32256 and host['unresolved_rows']==0 and host['actual_FG64_resolver']
    oldpixels=report(ROOT/'build/native-stable-all-fight-pixels-v72/validation.json',False)
    pixels=report(ROOT/'build/native-physical-fight-pixels-v73/validation.json',False)
    assert pixels['rows']==32256 and pixels['previously_missing_rows']==1636 and pixels['pixel_mismatches']==1580
    kinds=Counter(c['kind'] for c in pixels['failures'])
    assert kinds==dict(unrepresented_fixed_background_edge=1120,referee_font_pixels=460)
    key=lambda c:(c['match'],c['profile'],c['snapshot'],c['y'],c['tired'])
    old={key(c):c['matched'] for c in oldpixels['cases']};new={key(c):c['matched'] for c in pixels['cases']}
    assert old.keys()==new.keys()
    improved=sum(not old[k] and new[k] for k in old);regressed=sum(old[k] and not new[k] for k in old)
    assert improved==116 and regressed==0
    comparisons=[]
    for cc,expected,expected_memo,stack,flash in (('avr',816099,1005526,213,25026),('gcc16',779375,866403,189,24632)):
        baseline=report(ROOT/f'build/native-stable-fight-rows-{cc}-v72/validation.json')
        memo_only=report(ROOT/f'build/native-memo-fight-rows-{cc}-v73/validation.json')
        rows=report(ROOT/f'build/native-fast-fight-rows-{cc}-v73/validation.json')
        memo=report(ROOT/f'build/native-glyph-memo-{cc}-v73/validation.json')
        ordered=report(ROOT/f'build/native-ordered-foreground-key-{cc}-v73/validation.json')
        assert rows['rows']==rows['accepted_rows']==1008 and rows['rejected_rows']==0
        assert rows['transfer_faults']==2 and rows['invalid_inputs']==13
        assert rows['assembly_band_memo'] and rows['assembly_ordered_foreground_key'] and rows['mandatory_Begin_per_display']
        assert rows['ABI_and_memory_guards'] and rows['unchanged_SPI_image_and_OAM']
        assert rows['workspace_bytes']==368 and rows['reader_cache_in_shared448']
        assert rows['maximum_component_stack_bytes']==stack and rows['linked_component_text_bytes']==flash
        assert memo['cases']==memo['hits']==memo['key_epoch_reset_misses']==7168 and memo['invalid_Begin_cases']==8
        assert memo['maximum_hit_clocks']==56 and memo['assembly_saved_bytes']==0 and memo['workspace_bytes']==20
        assert memo['actual_linked_ASM'] and memo['all_key_components_and_actors_verified'] and memo['mandatory_Begin_reset_verified']
        assert ordered['cases']==7168 and ordered['fast_capacity_cases']==2695 and ordered['bounded_capacity_cases']==4473
        assert ordered['dense_OAM_cases']==1024 and ordered['empty_cases']==1126 and ordered['invalid_or_short_cases']==2797
        assert ordered['destination_atomic_on_failure'] and ordered['all61_sprites_ordered']
        assert ordered['Python_semantic_oracle'] and ordered['actual_AVR_C_differential'] and ordered['assembly_saved_bytes']==4
        assert ordered['ASM_clocks']<ordered['C_clocks']
        for v in (rows,memo_only,memo,ordered):
            assert v['component_only'] and not v['runtime_integrated'] and not v['ship_eligible']
            assert v['ABI_and_memory_guards'] and not v.get('new_static_SRAM_bytes',0) and not v.get('new_SPI_bytes',0)
        for a,b,c in zip(baseline['Sandman_single_color_field_attempts'],memo_only['Sandman_single_color_field_attempts'],rows['Sandman_single_color_field_attempts']):
            assert a['accepted_rows']==b['accepted_rows']==c['accepted_rows']==144
            assert a['SPI_payload_bytes']==8528 and b['SPI_payload_bytes']==c['SPI_payload_bytes']==1834
            assert b['clocks']==expected_memo and c['clocks']==expected and 124440<expected<expected_memo<a['clocks']
            assert not c['complete_field_prepared'] and c['SPI_hardware_payload_lower_bound_clocks']==29344
        comparisons.append(dict(compiler=cc,component_stack=stack,component_flash=flash,
            baseline=baseline['Sandman_single_color_field_attempts'],memo_only=memo_only['Sandman_single_color_field_attempts'],
            final=rows['Sandman_single_color_field_attempts']))
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_row_preparation_fast.md'):bind(path)
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    result=dict(passed=True,all_component_tests_passed=False,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v72.json',previous_goal_turn='progress',current_goal_turn='progress',
        release_sha256=prior['release_sha256'],capacity=131072,minimum_free_bytes=458,
        assembly_band_memo=True,assembly_ordered_foreground_key=True,shared_work_bytes=368,
        sampled_pixel_rows=32256,improved_pixel_rows=improved,regressed_pixel_rows=regressed,
        remaining_composed_pixel_mismatches=dict(kinds),comparisons=comparisons,
        all_performance_critical_elements_in_assembly=False,full_native_frontend_integrated=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False,field469_handoff_verified=False,whole_bout_pacing_verified=False,
        whole_game_preparation_deadline_verified=False,original_native_composited_fight_pixels_verified=False,
        packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v73:',len(bindings),'bindings; sampled row phase40-43% faster; pixel gate FAILS1580; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
