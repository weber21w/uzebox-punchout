#!/usr/bin/env python3
"""Audit the exact hybrid pixel bodies, actual native ISR and capacity scope."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v56.json'
    output.write_text('{"passed":false,"status":"incomplete","ship_eligible":false}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        assert bindings.get(str(path.resolve()),actual)==actual
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for source,digest in value.get('source_bindings',{}).items():bind(Path(source),digest)
        return value
    previous=report(ROOT/'build/native-motion-verification-v55.json')
    bodies=[report(ROOT/'build'/name/'validation.json') for name in
        ('native-direct-hybrid-avr-v56','native-direct-hybrid-avr-gcc16-v56')]
    for value in bodies:
        assert value['pixel_body_cases']==1304 and value['paths']=={'masked':825,'full':479}
        assert value['trim_windows']==254 and value['both_SPI_banks'] and value['exact_pixels_erase_ABI']
        assert value['pixel_body_clocks']==1523 and value['unchanged_pixel_timestamps']
        assert value['pending_trim_across_font'] and value['minimum_SPI_read_gap']>=16
        assert value['font_stub_clocks']==77 and value['post_font_receive_and_swap_clocks']==3
        assert value['mixer_padding_replacement_clocks']==16
        assert value['host_planner_queries']==3710464 and value['AVR_planner_queries']==1024
        assert not value['cache_implemented']
    isr=report(ROOT/'build/native-direct-isr-check-v56/validation.json')
    assert isr['actual_mixer_and_HSYNC_executed'] and isr['complete_ISR_timing_verified']
    assert len(isr['cases'])==3 and isr['minimum_SPI_read_gap']>=16
    assert all(v['cycles']==352833 and v['scanlines']==192 and v['all_video_sync_audio_exact'] and v['physical_stack'] for v in isr['cases'])
    assert isr['cases'][2]['PCM'] and isr['cases'][1]['KO']
    assert isr['actor_line_base_audits']==[
        dict(entries=1144,reachable_instructions=10073,r0_r1_untouched=True),
        dict(entries=156,reachable_instructions=1442,r0_r1_untouched=True)]
    assert isr['blank_actor_entries'] and not isr['original_ROM_gameplay_pixels_verified']
    assert isr['outer_IRQ_frame_excluded'] and not isr['whole_target_memory_fit_verified']
    cache=report(ROOT/'build/native-hybrid-cache-capacity-v56/validation.json')
    assert cache['actual_C_source_classifier'] and cache['base_opponent_poses_only']
    assert not cache['native_composition_capacity_proven'] and not cache['all_erase_policies_included']
    sandman=cache['cases'][11]
    assert sandman['maximum_single_hard_rows']==122 and sandman['maximum_pair_hard_rows']==238
    assert sandman['remaining_after_pixels_IDs_and_command_growth']==-948
    # A zero source code must really be blue, not an assumed transparent RGB.
    for match in range(14):
        image=bind(ROOT/f'build/native-extended-rows-v55/fight-{match:02}.bin')
        assert [image[31744+page*256] for page in range(3)]==[image[32816]]*3
    hybrid_bytes=len(bind(ROOT/'build/native-direct-isr-check-v56/hybrid/raster.bin'))
    reference_bytes=len(bind(ROOT/'build/native-direct-isr-check-v56/reference/raster.bin'))
    assert hybrid_bytes==29184 and reference_bytes==25982
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',previous['release_sha256'])
    for path in (ROOT/'docs/native_direct_hybrid.md',Path(__file__)):bind(path)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v55.json',release_sha256=previous['release_sha256'],
        hybrid_pixel_body=dict(paths=2,clocks=1523,cases_per_compiler=1304,
            planner_host_queries_per_compiler=3710464,planner_AVR_calls_per_compiler=1024,
            compilers=[v['compiler'] for v in bodies]),
        isolated_ISR=dict(actual_mixer=True,fields=3,field_clocks=352833,all_video_sync_audio_exact=True,
            synthetic_sources=True,blank_actors=True,outer_IRQ_frame_excluded=True,
            text_bytes=hybrid_bytes,reference_text_bytes=reference_bytes,text_increase=hybrid_bytes-reference_bytes),
        source_cache=dict(implemented=False,sandman_single_hard_rows=122,sandman_pair_hard_rows=238,
            two_field_cache_capacity_proven=False,whole_game_preparation_deadline_verified=False),
        full_native_frontend_integrated=False,full_target_flash_fit_verified=False,
        full_target_SRAM_and_stack_verified=False,field469_handoff_verified=False,
        whole_bout_pacing_verified=False,original_native_gameplay_pixels_verified=False,
        packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v56:',len(bindings),'bindings; exact hybrid ISR component; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
