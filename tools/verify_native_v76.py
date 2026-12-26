#!/usr/bin/env python3
"""Bind exact referee/clipping proofs and preserve the failing speed gate."""
import hashlib,json,subprocess
from pathlib import Path
from capture_native_display import unpack
ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v76.json';bindings={}
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        assert bindings.get(str(path.resolve()),actual)==actual,path;bindings[str(path.resolve())]=actual;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for path,h in v['source_bindings'].items():bind(Path(path),h)
        return v
    subprocess.run(['python3',str(ROOT/'tools/generate_native_referee_memo.py'),'--check'],check=True)
    prior=report(ROOT/'build/native-motion-verification-v75.json')
    font=report(ROOT/'build/native-referee-font-v76/validation.json')
    host=report(ROOT/'build/native-referee-fight-rows-host-v76/validation.json')
    expanded=report(ROOT/'build/native-referee-all-displays-host-v76/validation.json')
    pixels=report(ROOT/'build/native-referee-fight-pixels-v76/validation.json')
    all_pixels=report(ROOT/'build/native-referee-all-fight-pixels-v76/validation.json')
    guard=report(ROOT/'build/native-referee-guard-v76/validation.json')
    assert font['classes']==46 and font['light_rows']==346 and font['heavy_rows']==22 and font['unique_font_functions']==226
    assert font['font_bytes']==9070 and font['map_bytes']==2488 and font['selector_cases']==5152
    assert font['invalid_selector_cases']==9 and font['maximum_selector_clocks']==87 and font['draw_pixel_ABI_cases']==1384
    assert font['clip_lookup_cases']==22490 and font['clip_draw_pixel_ABI_cases']==44980 and font['all_right_clip_limits']==65
    assert font['invalid_clip_cases']==9 and font['maximum_clip_lookup_clocks']==1184 and font['clip_bridge_bytes']==154
    assert font['drawing_clocks']==77 and font['underlying_pixels_and_Y_preserved'] and font['actual_LPM_lookup']
    assert not font['new_static_SRAM_bytes'] and not font['new_SPI_bytes']
    loc=json.loads(bind(ROOT/'build/native-referee-font-v76/locations.json'))
    assert loc['font_base']==0x9600 and loc['font_end']==0xb96e and loc['map_base']==0xc000 and loc['map_bytes']==2488
    assert loc['bridge_base']==0x7e80 and loc['bridge_end']==0x7f1a and loc['bridge_words']==[16196,16194,16192,16198]
    assert loc['bridge_end']<=0x8000 and loc['font_end']<=loc['map_base'] and loc['map_base']+loc['map_bytes']<=0xd000<61440
    assert host['rows']==32256 and host['selected_fields']==112 and host['unresolved_rows']==0
    assert expanded['rows']==122400 and expanded['selected_fields']==425 and expanded['unresolved_rows']==0
    assert expanded['every_captured_referee_display_included']
    capture_path=ROOT/'build/native-roster-display-v54';captures=report(capture_path/'validation.json');ref_displays=0
    included={(c['match'],c['profile']):{f['snapshot'] for f in c['fields']} for c in expanded['cases']}
    for c in captures['cases']:
        path=capture_path/c['snapshot_file'];bind(path,c['sha256'])
        for index,snap in enumerate(unpack(path)):
            if any(snap[band*32+x]<253 for band in range(17,23) for x in range(8,25)) or any(snap[1024+24*32+x]<253 for x in range(24,32)):
                assert index in included[c['match'],c['profile']];ref_displays+=1
    assert ref_displays==319
    for v,rows in ((pixels,32256),(all_pixels,122400)):
        assert v['rows']==rows and v['executed_font_calls']==rows and v['pixel_mismatches']==0
        assert v['improved_referee_rows']==460 and v['regressed_referee_rows']==0 and v['font_clocks']==77
        assert v['original_PPU_and_all_sprite_priority_reference'] and v['Mac_colors_projected_to_existing_port']
        assert not v['full_ISR_and_upper_screen_verified'] and not v['field469_verified'] and not v['whole_bout_pacing_verified']
    sandman=[c for c in pixels['cases'] if c['match']==11 and c['profile']=='pressure' and c['snapshot']==0]
    assert len(sandman)==288 and all(c['matched'] for c in sandman)
    assert guard['cases']==19488 and guard['all_class_fine_match_admissions']==5152 and guard['randomized_cases']==14336
    assert guard['selected']==9284 and guard['light_rows']==8860 and guard['heavy_rows']==424
    assert guard['preserved_old_plans']==4464 and guard['rejected']==5740 and guard['invalid_program_rows']==9284
    assert guard['front_overlap_rejections']==1944 and guard['behind_sprite_admissions']==2554 and guard['linear_wraparound_rejections']==776
    assert guard['all_inputs_and_failure_outputs_unchanged'] and guard['source_replacement_requires_explicit_empty_foreground']
    assert not guard['whole_game_state_coverage_verified']
    comparisons=[]
    for cc,clock,stack,flash,self_clocks,line_clocks in (('avr',852740,213,43050,299718,106175),('gcc16',799625,196,42882,245086,98733)):
        rows=report(ROOT/f'build/native-referee-fight-rows-{cc}-v76/validation.json')
        assert rows['rows']==rows['accepted_rows']==2022 and rows['rejected_rows']==0 and rows['clipped_capture_fixtures']==6
        assert rows['transfer_faults']==rows['edge_instruction_faults']==rows['referee_selector_instruction_faults']==rows['right_clip_instruction_faults']==2
        assert rows['invalid_inputs']==13 and rows['ABI_and_memory_guards'] and rows['unchanged_SPI_image_and_OAM']
        assert rows['maximum_component_stack_bytes']==stack and rows['linked_component_text_bytes']==flash and rows['binary_extent_bytes']==60942
        assert rows['profiled_Sandman_rows']==144;profile=rows['Sandman_row_phase_instruction_profile']
        assert sum(profile.values())==clock and profile['PO_NativeFightRows_MemoRefereeBuild']==self_clocks
        assert profile['PO_NativeMapper_Sprites']==139504 and profile['PO_NativeMapper_LineHigh']==line_clocks
        assert profile['PO_NativeRow_Foreground']==86962 and profile['kernel_SpiRamReadInto']==60088 and profile['kernel_SPI_address_helpers']==52218
        assert 'assembly_without_function_size' not in profile
        for attempt in rows['Sandman_single_color_field_attempts']:
            assert attempt['attempted_rows']==attempt['accepted_rows']==144 and attempt['clocks']==clock>124440
            assert attempt['SPI_payload_bytes']==1834 and not attempt['complete_field_prepared']
        comparisons.append(dict(compiler=cc,row_phase_clocks=clock,component_stack=stack,component_flash=flash,instruction_profile=profile))
    # No image allocator ran during this turn: retain all actual128K data.
    allocated=report(ROOT/'build/native-referee-ready-allocated-v75/validation.json')
    assert allocated['minimum_free_bytes']==20791 and allocated['cases'][11]['free_bytes']==30758
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_referee_renderer.md',ROOT/'tools/capture_native_display.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,all_selected_functional_component_tests_passed=True,all_component_tests_passed=False,
        all_timing_gates_passed=False,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v75.json',previous_goal_turn='progress',current_goal_turn='progress',
        release_sha256=prior['release_sha256'],capacity=131072,minimum_free_bytes=20791,Sandman_free_bytes=30758,
        exact_referee_font_and_heavy_source_selection_implemented=True,all65_right_clip_limits_verified=True,
        right_clip_draw_cases=44980,guard_fuzz_cases=19488,sampled_body_pixel_rows=32256,expanded_body_pixel_rows=122400,
        every_captured_referee_display_verified=319,expanded_displays=425,remaining_body_pixel_mismatches=0,
        full_native_frontend_integrated=False,all_performance_critical_elements_in_assembly=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,physical_IRQ_SPI_admission_verified=False,
        field469_handoff_verified=False,whole_bout_pacing_verified=False,whole_game_preparation_deadline_verified=False,
        whole_game_content_and_state_coverage_verified=False,full_ISR_and_upper_screen_verified=False,
        comparisons=comparisons,packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v76:',len(bindings),'bindings; all122400 expanded body rows match; all65 right clips pass; speed gate FAILS; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
