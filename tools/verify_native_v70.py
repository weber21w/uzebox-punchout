#!/usr/bin/env python3
"""Bind joined live inputs, actual coverage gaps and assembly sprite mapping."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v70.json';bindings={}
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or h==expected,path
        assert bindings.get(str(path.resolve()),h)==h,path
        bindings[str(path.resolve())]=h;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for p,h in v['source_bindings'].items():bind(Path(p),h)
        return v
    prior=report(ROOT/'build/native-motion-verification-v69.json')
    host=report(ROOT/'build/native-fight-rows-host-v70/validation.json')
    gaps=report(ROOT/'build/native-fight-row-gaps-v70/validation.json')
    assert host['coverage_audit'] and not host['all_sampled_rows_resolved']
    assert host['profiles']==14 and host['selected_fields']==112 and host['rows']==30620
    assert host['unresolved_rows']==1636 and len(host['failures'])==1636
    assert host['distinct_PPU_snapshots_checked']==7806 and host['original_static_trigger_cells_verified']==13363872
    assert host['independent_line_latch_checks']==32256 and host['workspace_bytes']==348 and host['metadata_cache_bytes']==16
    assert host['real_current_128K_images'] and host['original_ROM_captured_inputs'] and not host['fresh_ROM_execution']
    assert not host['final_composited_fight_pixels_verified'] and not host['AVR_deadline_verified']
    assert gaps['audit_only'] and gaps['rejected_sample_rows']==1636 and len(gaps['affected_classes'])==32
    assert gaps['all_rejections_solo_Mac'] and gaps['all_rejections_with_behind_background_sprites']
    assert gaps['classification_and_mapper_keys_exact'] and gaps['empty_foreground_substitution_not_safe']
    assert gaps['empty_foreground_substitution_counts']==dict(still_unrepresented_with_empty_foreground=154,
        unsafe_source_replacement_if_foreground_omitted=1482)
    assert gaps['pure_Mac_classes']==197 and gaps['pure_Mac_fine_templates']==1576
    assert gaps['all_pure_Mac_templates_individually_fit77_clocks'] and gaps['maximum_unpadded_drawing_clocks']==66
    assert gaps['maximum_rejected_class_points']==24 and gaps['new_unique_shapes']==292
    assert gaps['new_unique_shapes_for_all_fines_of_rejected_classes']==112
    assert not gaps['generic_fallback_font_assembled'] and not gaps['generic_fallback_allocated']
    assert not gaps['foreground_composition_or_full_target_fit_proven']
    comparisons=[]
    for cc in ('avr','gcc16'):
        mapper=report(ROOT/f'build/native-mapper-sprites-{cc}-v70/validation.json')
        rows=report(ROOT/f'build/native-fight-rows-{cc}-v70/validation.json')
        assert mapper['profiles']==14 and mapper['selected_distinct_ROM_oam']==185
        assert mapper['seeded_OAM_cases']==1024 and mapper['all_Y_first_eight_cases']==480
        assert mapper['ASM_C_pattern_address_differentials']==16376 and mapper['invalid_cases']==8
        assert mapper['ASM_clocks']==12789316<mapper['C_clocks']
        assert mapper['ASM_maximum_clocks']==1086<mapper['C_maximum_clocks']
        assert mapper['saved_register_bytes']==0 and mapper['new_static_SRAM_bytes']==0
        assert mapper['ABI_and_OAM_guards'] and mapper['first_eight_invisible_helpers_and_dummy_FE']
        assert mapper['physical_AVR_stack'] and not mapper['SPI_cost_included']
        assert rows['real_kernel_SPI_and_sparse_table_reads'] and rows['assembly_sprite_mapper'] and rows['profiles']==14
        assert rows['rows']==1008 and rows['accepted_rows']==928 and rows['rejected_rows']==80
        assert rows['host_semantic_bytes_and_rejections_identical'] and rows['unchanged_SPI_image_and_OAM']
        assert rows['ABI_and_memory_guards'] and rows['reader_cache_in_shared448'] and rows['workspace_bytes']==348
        assert rows['transfer_faults']==2 and rows['invalid_inputs']==13 and rows['minimum_SPI_read_gap']>=17
        assert rows['new_SPI_allocation_bytes']==rows['new_static_SRAM_in_producer']==0
        assert not rows['complete_native_row_coverage'] and not rows['final_composited_pixels_verified']
        assert not rows['whole_bout_pacing_verified'] and not rows['whole_game_deadline_verified'] and not rows['field469_verified']
        assert len(rows['Sandman_single_color_field_attempts'])==2
        for attempt in rows['Sandman_single_color_field_attempts']:
            assert attempt['match']==11 and attempt['attempted_rows']==144 and attempt['accepted_rows']==124
            assert not attempt['complete_field_prepared'] and attempt['clocks']>124440
            assert attempt['SPI_hardware_payload_lower_bound_clocks']==16*attempt['SPI_payload_bytes']
            assert attempt['SPI_payload_bytes']==14576 and attempt['SPI_hardware_payload_lower_bound_clocks']>124440
        for v in (mapper,rows):assert v['component_only'] and not v['runtime_integrated'] and not v['ship_eligible']
        comparisons.append(dict(compiler=cc,mapper_ASM_clocks=mapper['ASM_clocks'],mapper_C_clocks=mapper['C_clocks'],
            joined_component_stack_bytes=rows['maximum_component_stack_bytes'],
            joined_component_text_bytes=rows['linked_component_text_bytes'],
            Sandman_single_color_field_attempts=rows['Sandman_single_color_field_attempts']))
    assert host['component_only'] and not host['runtime_integrated'] and not host['ship_eligible']
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_fight_rows.md'):bind(path)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v69.json',release_sha256=prior['release_sha256'],
        capacity=131072,minimum_free_bytes=485,joined_live_mapper_glyph_priority_predictor_producer=True,
        assembly_sprite_mapper=True,complete_sampled_native_row_coverage=False,unresolved_sample_rows=1636,
        exact_pure_Mac_drawing_templates=1576,generic_solo_overlay_implemented=False,
        workspace_bytes=348,metadata_cache_in_existing448=True,new_SPI_allocation_bytes=0,
        comparisons=comparisons,all_performance_critical_elements_in_assembly=False,
        full_native_frontend_integrated=False,full_target_flash_fit_verified=False,
        full_target_SRAM_and_stack_verified=False,physical_IRQ_SPI_admission_verified=False,
        field469_handoff_verified=False,whole_bout_pacing_verified=False,
        whole_game_preparation_deadline_verified=False,original_native_composited_fight_pixels_verified=False,
        packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v70:',len(bindings),'bindings; joined row producer/assembly mapper; coverage and pacing INCOMPLETE')


if __name__=='__main__':main()
