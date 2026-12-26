#!/usr/bin/env python3
"""Bind full-table source collection and exact referee data; retain failures."""
import hashlib,json
from pathlib import Path
from pose_avr_test_cpu import load
ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v75.json';bindings={}
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path.resolve()),actual)==actual,path;bindings[str(path.resolve())]=actual;return raw
    def report(path,expected=True):
        v=json.loads(bind(path));assert v['passed']==expected,path
        for path,h in v['source_bindings'].items():bind(Path(path),h)
        return v
    prior=report(ROOT/'build/native-motion-verification-v74.json')
    compressed=report(ROOT/'build/native-compressed-seed-allocated-v75/validation.json')
    collected=report(ROOT/'build/native-collected-sources-allocated-v75/validation.json')
    planned=report(ROOT/'build/native-referee-collected-palette-plan-v75/validation.json')
    referee=report(ROOT/'build/native-referee-sources-allocated-v75/validation.json')
    final=report(ROOT/'build/native-referee-ready-allocated-v75/validation.json')
    graph=report(ROOT/'build/native-collected-source-graph-v75/validation.json')
    host=report(ROOT/'build/native-collected-fight-rows-host-v75/validation.json')
    pixels=report(ROOT/'build/native-collected-fight-pixels-v75/validation.json',False)
    assert compressed['minimum_free_bytes']==576 and compressed['original_registers_and_all256_OAM_bytes_retained']
    assert collected['removed_records']==21448 and collected['minimum_free_bytes']==21384
    assert collected['all_metadata_roots_and_foreground_vectors_preserved'] and collected['all_reachable_normal_tired_records_byte_exact']
    assert planned['all_requested_plans_feasible'] and len(planned['cases'])==14
    assert all(c['mode']=='extend' and c['feasible'] for c in planned['cases'])
    assert referee['referee_heavy_rows']==22 and referee['minimum_free_bytes']==20906
    assert referee['old_sources_IDs_bytes_normal_tired_pixels_unchanged']
    assert referee['every_crowd_profile_body_red_restore_normal_and_tired_verified']
    assert final['extension']=='NV51' and final['original_NV51_reader_required'] and not final['compressed_reader_required']
    assert final['capacity']==131072 and final['profiles']==14 and final['minimum_free_bytes']==20791
    assert final['cases'][11]['free_bytes']==30758 and sum(c['records'] for c in final['cases'])==17539
    for match in range(14):
        image=bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin')
        layout=json.loads(bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.json'))
        assert len(image)==131072 and hashlib.sha256(image).hexdigest()==layout['sha256']
        assert image[31712:31716]==b'NV51' and len(layout['referee_sources']['rows'])==22
        assert not layout['referee_sources']['runtime_selected']
    assert graph['complete_NR52_roots']==3416 and graph['actual_C_predictor_selected_rows']==68538
    assert graph['actual_C_foreground_vector_decodes']==49728 and graph['normal_tired_source_pixels_checked']==2205568
    assert graph['all_stored_domains_priorities_and_origins_preserved'] and not graph['every_possible_game_state_coverage_proven']
    assert host['rows']==32256 and host['selected_fields']==112 and host['unresolved_rows']==0
    assert pixels['rows']==32256 and pixels['pixel_mismatches']==460 and pixels['pixel_regressions_from_collection']==0
    sandman=[c for c in pixels['cases'] if c['match']==11 and c['profile']=='pressure' and c['snapshot']==0]
    assert len(sandman)==288 and all(c['matched'] for c in sandman)
    comparisons=[]
    for cc,clock,plain_clock,rle_clock,stack in (('avr',848498,10481,94874,211),('gcc16',798327,9941,85399,190)):
        rle_legacy=report(ROOT/f'build/native-compressed-seed-legacy-{cc}-v75/validation.json')
        rle=report(ROOT/f'build/native-compressed-seed-{cc}-v75/validation.json')
        seed=report(ROOT/f'build/native-collected-seed-{cc}-v75/validation.json')
        rows=report(ROOT/f'build/native-collected-fight-rows-{cc}-v75/validation.json')
        init=report(ROOT/f'build/native-collected-source-init-{cc}-v75/validation.json')
        records=report(ROOT/f'build/native-collected-source-records-{cc}-v75/validation.json')
        assert rle_legacy['compressed_reader_legacy_compatibility'] and rle_legacy['profiles']==14
        assert rle['host_calls']==2122 and rle['host_actual_faults']==1200 and rle['AVR_receive_faults']==382
        assert rle['valid_synthetic_streams']==276 and rle['fuzzy_OAM_streams']==256 and rle['maximum_encoded_bytes_tested']==584
        assert seed['profiles']==14 and seed['format']=='NV51/VH50' and seed['LTO']
        assert seed['AVR_receive_faults']==322 and seed['malformed_images']==23 and seed['valid_synthetic_fragmentations']==37
        for report_,expected_clock in ((rle,rle_clock),(seed,plain_clock)):
            times=[c for c in report_['per_profile_timings'] if c['match']==11]
            assert len(times)==2 and all(c['clocks']==expected_clock for c in times)
        assert rows['rows']==rows['accepted_rows']==1440 and rows['rejected_rows']==0
        assert rows['transfer_faults']==rows['edge_instruction_faults']==2 and rows['invalid_inputs']==13
        assert rows['maximum_component_stack_bytes']==stack and rows['ABI_and_memory_guards']
        for attempt in rows['Sandman_single_color_field_attempts']:
            assert attempt['attempted_rows']==attempt['accepted_rows']==144 and attempt['clocks']==clock>124440
            assert not attempt['complete_field_prepared']
        assert init['valid_owners']==28 and init['malformed_directories']==746 and init['actual_transfer_faults']==660
        assert records['actual_ASM_record_descriptions']==17539 and records['actual_ASM_invalid_ID_rejections']==98
        assert records['every_rooted_and_new_referee_source_exact'] and records['unchanged_SPI_images']
        comparisons.append(dict(compiler=cc,plain_seed_clocks=plain_clock,RLE_seed_clocks=rle_clock,
                                row_phase_clocks=clock,component_stack=stack))
    # Existing fonts' direct palette reads must only name the preserved red
    # anchors. Do not infer this from old body source usage alone.
    reads=set()
    for relative in ('build/native-components-avr-v42/Playable.elf','build/native-extended-rows-v55/extension.elf','build/native-solo-mac-font-v71/solo.elf'):
        path=ROOT/relative;bind(path);program,_=load(path)
        for op in program.values():
            if op[0]=='lds':
                at=int(op[1][1],0)
                if 0x100<=at<0x400:reads.add(at)
    assert reads=={0x101,0x102,0x103,0x104}
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path in (Path(__file__),ROOT/'docs/native_source_collection.md',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,all_component_tests_passed=False,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v74.json',previous_goal_turn='progress',current_goal_turn='progress',
        release_sha256=prior['release_sha256'],capacity=131072,minimum_free_bytes=20791,Sandman_free_bytes=30758,
        unreferenced_records_removed=21448,all_stored_source_domains_and_normal_tired_pixels_preserved=True,
        heavy_referee_source_rows_allocated=308,referee_sources_runtime_selected=False,light_referee_fonts_implemented=False,
        exact_optional_compressed_seed_implemented=True,final_candidate_uses_faster_original_plain_seed=True,
        sampled_pixel_rows=32256,regressed_pixel_rows=0,remaining_referee_pixel_mismatches=460,
        first_sampled_Sandman_body_matches_normal_and_tired=True,all_performance_critical_elements_in_assembly=False,
        full_native_frontend_integrated=False,full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False,field469_handoff_verified=False,whole_bout_pacing_verified=False,
        whole_game_preparation_deadline_verified=False,original_native_composited_fight_pixels_verified=False,
        comparisons=comparisons,packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v75:',len(bindings),'bindings; all-table collection +308 exact referee rows; min free20791; pixel gate FAILS460; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
