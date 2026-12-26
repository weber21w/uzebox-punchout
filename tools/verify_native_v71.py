#!/usr/bin/env python3
"""Bind exact overlays and physical placement, retaining the failed pixel gate."""
import hashlib,json
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v71.json';bindings={}
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or h==expected,path
        assert bindings.get(str(path.resolve()),h)==h,path;bindings[str(path.resolve())]=h;return raw
    def report(path,expect_pass=True):
        v=json.loads(bind(path));assert v['passed']==expect_pass,path
        for p,h in v['source_bindings'].items():bind(Path(p),h)
        return v
    prior=report(ROOT/'build/native-motion-verification-v70.json')
    font=report(ROOT/'build/native-solo-mac-font-v71/validation.json')
    host=report(ROOT/'build/native-fight-rows-overlay-host-v71/validation.json')
    guard=report(ROOT/'build/native-solo-mac-guard-v71/validation.json')
    pixels=report(ROOT/'build/native-solo-mac-pixels-v71/validation.json',False)
    aliases=report(ROOT/'build/native-foreground-tired-audit-v71/validation.json')
    assert font['classes']==197 and font['fine_rows']==1576 and font['new_functions']==292 and font['reused_rows']==1225
    assert (font['new_font_bytes'],font['lookup_map_bytes'],font['bridge_bytes'])==(5434,5388,4)
    assert (font['B_drawing_clocks'],font['bridge_clocks'],font['total_drawing_clocks'])==(74,3,77)
    assert font['draw_pixel_ABI_cases']==6304 and font['assembly_lookup_cases']==1576 and font['invalid_lookup_cases']==51
    assert font['maximum_lookup_clocks']==63 and font['actual_LPM_lookup'] and font['arbitrary_underlying_pixels_preserved']
    assert font['new_SPI_allocation_bytes']==font['new_static_SRAM_bytes']==0
    assert not font['final_font_relocation_verified'] and not font['full_target_flash_fit_verified']
    assert host['solo_Mac_overlay'] and host['all_sampled_rows_resolved'] and host['base_metadata_unchanged']
    assert host['rows']==32256 and host['unresolved_rows']==0 and host['selected_fields']==112 and host['profiles']==14
    assert not host['fresh_ROM_execution'] and not host['final_composited_fight_pixels_verified']
    assert guard['cases']==7168 and guard['exact_new_overlays']==4426 and guard['pre_existing_plans_preserved']==693
    assert guard['pre_existing_plans_replaced_by_exact_overlay']==3213 and guard['atomic_rejections']==2049
    assert guard['front_overlap_rejections']==607 and guard['canonical_empty_comparisons']==128 and not guard['ROM_execution']
    assert pixels['diagnostic_complete'] and pixels['all_remaining_mismatches_classified']
    assert pixels['physical_body_buffer_coordinates'] and pixels['Mac_colors_projected_to_existing_port']
    assert pixels['rows']==1884 and pixels['previously_missing_rows']==1636 and pixels['executed_font_calls']==1884
    assert pixels['font_clocks']==77 and pixels['pixel_mismatches']==23
    kinds=Counter(c['kind'] for c in pixels['failures'])
    assert kinds==dict(tired_foreground_palette_alias=13,unrepresented_fixed_background_edge=10)
    new_sandman=[c for c in pixels['cases'] if c['match']==11 and c['profile']=='pressure' and c['snapshot']==0 and 190<=c['y']<=209]
    assert len(new_sandman)==40 and all(c['matched'] for c in new_sandman)
    assert aliases['all_FG64_vector_IDs_audited'] and aliases['profiles']==14 and aliases['images_unchanged']
    assert (aliases['unsafe_IDs'],aliases['existing_stable_aliases'],aliases['synthesized_stable_records'],aliases['still_requires_codebook_work'])==(116,29,87,0)
    assert not aliases['alternatives_allocated'] and not aliases['physical_X_and_final_allocation_verified']
    comparisons=[]
    for cc in ('avr','gcc16'):
        rows=report(ROOT/f'build/native-fight-rows-overlay-{cc}-v71/validation.json')
        assert rows['rows']==rows['accepted_rows']==1008 and rows['rejected_rows']==0
        assert rows['solo_Mac_overlay'] and rows['complete_sampled_native_row_coverage']
        assert rows['assembly_sprite_mapper'] and rows['real_kernel_SPI_and_sparse_table_reads']
        assert rows['host_semantic_bytes_and_rejections_identical'] and rows['ABI_and_memory_guards'] and rows['unchanged_SPI_image_and_OAM']
        assert rows['transfer_faults']==2 and rows['invalid_inputs']==13 and rows['minimum_SPI_read_gap']>=17
        assert rows['new_SPI_allocation_bytes']==rows['new_static_SRAM_in_producer']==0
        attempts=rows['Sandman_single_color_field_attempts'];assert len(attempts)==2
        for a in attempts:
            assert a['attempted_rows']==a['accepted_rows']==144 and not a['complete_field_prepared']
            assert a['SPI_payload_bytes']==8528 and a['SPI_hardware_payload_lower_bound_clocks']==136448>124440
            assert a['clocks']>124440
        comparisons.append(dict(compiler=cc,component_stack=rows['maximum_component_stack_bytes'],
            component_flash=rows['linked_component_text_bytes'],Sandman_row_preparation=attempts))
        assert rows['component_only'] and not rows['runtime_integrated'] and not rows['ship_eligible']
    for v in (font,host,guard,pixels):assert v['component_only'] and not v['runtime_integrated'] and not v['ship_eligible']
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for p in (Path(__file__),ROOT/'docs/native_solo_mac.md'):bind(p)
    result=dict(passed=True,all_component_tests_passed=False,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v70.json',release_sha256=prior['release_sha256'],
        capacity=131072,minimum_free_bytes=485,exact_solo_Mac_overlay_implemented=True,
        assembly_LPM_lookup=True,physical_fallback_and_font_coordinate_conversion_corrected=True,
        previously_missing_sampled_Sandman_rows190_209_match=True,unresolved_sampled_semantic_rows=0,
        remaining_composed_pixel_mismatches=dict(kinds),foreground_stable_alternatives_allocated=False,
        all_performance_critical_elements_in_assembly=False,full_native_frontend_integrated=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False,field469_handoff_verified=False,whole_bout_pacing_verified=False,
        whole_game_preparation_deadline_verified=False,original_native_composited_fight_pixels_verified=False,
        comparisons=comparisons,packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v71:',len(bindings),'bindings; 20 Sandman row gaps closed; pixel gate FAILS23; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
