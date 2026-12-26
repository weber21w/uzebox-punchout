#!/usr/bin/env python3
"""Bind exact edge rendering and the full referee plan, keeping failures."""
import hashlib,json,subprocess
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v74.json';bindings={}
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        assert bindings.get(str(path.resolve()),actual)==actual,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path,expected=True):
        value=json.loads(bind(path));assert value['passed']==expected,path
        for p,h in value['source_bindings'].items():bind(Path(p),h)
        return value
    subprocess.run(['python3',str(ROOT/'tools/generate_native_edge_memo.py'),'--check'],check=True)
    prior=report(ROOT/'build/native-motion-verification-v73.json')
    font=report(ROOT/'build/native-fight-edge-font-v74/validation.json')
    host=report(ROOT/'build/native-edge-fight-rows-host-v74/validation.json')
    pixels=report(ROOT/'build/native-edge-fight-pixels-v74/validation.json',False)
    oldpixels=report(ROOT/'build/native-physical-fight-pixels-v73/validation.json',False)
    audit=report(ROOT/'build/native-referee-representation-audit-v74/validation.json')
    assert font['profiles']==14 and font['fixed_snapshot_audits']==7806
    assert font['all256_viewports'] and font['all4_banks'] and font['functions']==219
    assert font['selector_cases']==114688 and font['invalid_selector_cases']==7 and font['draw_pixel_ABI_cases']==876
    assert font['drawing_clocks']==77 and font['maximum_lookup_clocks']==57
    assert font['font_bytes']==3156 and font['map_bytes']==1550 and font['assembly_saved_bytes']==0
    assert font['normal_tired_underlays_preserved'] and font['original_CHR_and_fixed_NT1_pixels']
    assert not font['new_static_SRAM_bytes'] and not font['new_SPI_allocation_bytes']
    assert not font['final_font_relocation_verified'] and not font['full_target_flash_fit_verified']
    assert host['rows']==32256 and host['unresolved_rows']==0 and host['selected_fields']==112
    assert host['fixed_background_edge'] and host['actual_FG64_resolver']
    assert pixels['rows']==32256 and pixels['previously_missing_rows']==1636 and pixels['pixel_mismatches']==460
    kinds=Counter(c['kind'] for c in pixels['failures']);assert kinds==dict(referee_font_pixels=460)
    key=lambda c:(c['match'],c['profile'],c['snapshot'],c['y'],c['tired'])
    old={key(c):c['matched'] for c in oldpixels['cases']};new={key(c):c['matched'] for c in pixels['cases']}
    assert old.keys()==new.keys();improved=sum(not old[k] and new[k] for k in old);regressed=sum(old[k] and not new[k] for k in old)
    assert improved==1120 and regressed==0
    sandman=[c for c in pixels['cases'] if c['match']==11 and c['profile']=='pressure' and c['snapshot']==0]
    assert len(sandman)==288 and all(c['matched'] for c in sandman)
    assert audit['audit_only'] and audit['known_referee_classes']==46 and audit['fine_rows']==368
    assert audit['exact_font_rows']==346 and audit['requires_SPI_rows']==22 and audit['maximum_points']==53
    assert audit['snapshot_palette_audits']==7806 and audit['source_colors_separate_from_Mac']
    assert audit['prospective_sources_fit_all14_with_compressed_seed'] and audit['minimum_planned_free_bytes']==54
    assert not audit['resident_images_written'] and not audit['crowd_palette_consumer_safety_verified']
    assert not audit['runtime_compressed_seed_decoder_implemented'] and not audit['actual_AVR_seed_decode_verified']
    comparisons=[]
    for cc,clock,stack,flash in (('avr',848498,211,30008),('gcc16',798327,190,29482)):
        rows=report(ROOT/f'build/native-edge-fight-rows-{cc}-v74/validation.json')
        assert rows['rows']==rows['accepted_rows']==1440 and rows['rejected_rows']==0
        assert rows['transfer_faults']==2 and rows['edge_instruction_faults']==2 and rows['invalid_inputs']==13
        assert rows['fixed_background_edge'] and rows['assembly_band_memo'] and rows['assembly_ordered_foreground_key']
        assert rows['ABI_and_memory_guards'] and rows['unchanged_SPI_image_and_OAM']
        assert rows['maximum_component_stack_bytes']==stack and rows['linked_component_text_bytes']==flash
        for attempt in rows['Sandman_single_color_field_attempts']:
            assert attempt['attempted_rows']==attempt['accepted_rows']==144
            assert attempt['SPI_payload_bytes']==1834 and attempt['clocks']==clock>124440
            assert not attempt['complete_field_prepared']
        assert rows['component_only'] and not rows['runtime_integrated'] and not rows['ship_eligible']
        comparisons.append(dict(compiler=cc,component_stack=stack,component_flash=flash,Sandman_row_preparation=rows['Sandman_single_color_field_attempts']))
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_fight_edge.md',ROOT/'tools/generate_native_edge_memo.py'):bind(path)
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    result=dict(passed=True,all_component_tests_passed=False,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v73.json',previous_goal_turn='progress',current_goal_turn='progress',
        release_sha256=prior['release_sha256'],capacity=131072,minimum_free_bytes=458,
        exact_fixed_background_edge_implemented=True,new_SPI_allocation_bytes=0,
        sampled_pixel_rows=32256,improved_pixel_rows=1120,regressed_pixel_rows=0,
        first_sampled_Sandman_body_matches_normal_and_tired=True,remaining_composed_pixel_mismatches=dict(kinds),
        full_referee_representation_audited=True,referee_SPI_and_compressed_seed_implemented=False,
        proposed_minimum_free_bytes_after_referee_sources=54,
        all_performance_critical_elements_in_assembly=False,full_native_frontend_integrated=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False,field469_handoff_verified=False,whole_bout_pacing_verified=False,
        whole_game_preparation_deadline_verified=False,original_native_composited_fight_pixels_verified=False,
        comparisons=comparisons,packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v74:',len(bindings),'bindings; fixed edge matches; referee pixel gate FAILS460; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
