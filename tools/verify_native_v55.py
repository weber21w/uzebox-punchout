#!/usr/bin/env python3
"""Bind the extended row allocation, guarded C lookup and real AVR evidence."""
import hashlib
import json
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v55.json'
    output.write_text('{"passed":false,"status":"incomplete","ship_eligible":false}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        assert bindings.get(str(path.resolve()),actual)==actual
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for source,digest in value.get('source_bindings',{}).items():bind(Path(source),digest)
        return value
    previous=report(ROOT/'build/native-motion-verification-v54.json')
    occlusion=report(ROOT/'build/native-glyph-occlusion-v55/validation.json')
    assert occlusion['source_display_fields']==14336 and occlusion['actual_C_queries']==14384
    assert occlusion['weighted_new_Mac_rows']==30384 and occlusion['weighted_occluded_rows']==0
    assert occlusion['weighted_rows_with_referee']==0 and occlusion['unique_semantic_cases']==4513
    assert occlusion['requires_exact_foreground_source'] and not occlusion['whole_fight_pixels_verified']
    allocation=report(ROOT/'build/native-extended-rows-v55/validation.json')
    assert allocation['total_classes']==243 and allocation['new_row_programs']==232
    assert allocation['minimum_free_bytes']==5068 and len(allocation['cases'])==14
    assert allocation['required_lookup']=='PO_NativeRowExtended_Find'
    assert allocation['old_drawing_and_record_operands_preserved'] and not allocation['font_addresses_final']
    assert allocation['calibration_extension_base']==0x6600
    for case in allocation['cases']:
        assert case['stream_bytes']-case['old_stream_bytes']==511
        image=bind(ROOT/f"build/native-extended-rows-v55/fight-{case['match']:02}.bin",case['sha256'])
        assert len(image)==131072
        stream=bind(ROOT/f"build/native-extended-rows-v55/lookup-{case['match']:02}.bin")
        assert stream[:4]==b'NR52' and struct.unpack_from('<H',stream,6)[0]==243
    avr=[report(ROOT/'build'/name/'validation.json') for name in
        ('native-extended-rows-avr-v55','native-extended-rows-avr-gcc16-v55')]
    expected=dict(old_queries_unchanged=313944,new_origin_queries=25984,executed_composition_queries=4513,
        executed_composition_rows=30384,foreground_fuzz=57344,foreground_fuzz_rejected=13362,
        foreground_fuzz_accepted=43982,edge_priority_queries=448,malformed_rejections=154,
        calibrated_font_AVR_cases=928,AVR_selection_queries=3850)
    for value in avr:
        assert value['counts']==expected and value['physical_kernel_SPI'] and value['minimum_SPI_read_gap']>=16
        assert value['LTO'] and value['calibrated_row_clocks']==77
        assert not value['font_addresses_final'] and not value['whole_fight_foreground_verified']
    cache=report(ROOT/'build/native-direct-cache-capacity-v55/validation.json')
    assert cache['base_opponent_poses_only'] and not cache['native_composition_capacity_proven']
    assert not cache['cache_implemented'] and len(cache['cases'])==14
    sandman=cache['cases'][11];assert sandman['match']==11
    assert sandman['maximum_pose_pair_trimmed_rows']==239 and sandman['expanded_pixels_and_u16_tags_bytes']==5736
    assert max(c['maximum_pose_pair_trimmed_rows'] for c in cache['cases'])==244
    release=ROOT/'dist/128k/PUNCHOUT.UZE'
    assert hashlib.sha256(bind(release)).hexdigest()==previous['release_sha256']
    for path in (ROOT/'docs/native_extended_rows.md',Path(__file__)):bind(path)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,
        release_sha256=previous['release_sha256'],previous_checkpoint='native-motion-verification-v54.json',
        new_programs=232,total_classes=243,component_images=dict(profiles=14,bytes_per_image=131072,
            minimum_free_bytes=5068,production_selected=False),
        new_composition=dict(captured_fields=14336,weighted_rows=30384,semantic_cases=4513,
            captured_front_overlap_rows=0,guarded_lookup=True,unseen_front_overlap_handling_complete=False),
        AVR=dict(compilers=[v['compiler'] for v in avr],counts_per_compiler=expected,
            row_clocks=77,component_stack_bytes=[v['maximum_component_stack_bytes'] for v in avr],
            maximum_call_clocks=[v['maximum_call_clocks'] for v in avr]),
        calibration_font_address_only=True,full_native_foreground_composition_verified=False,
        direct_record_raster_integrated=False,full_target_flash_fit_verified=False,
        field469_handoff_verified=False,whole_bout_pacing_verified=False,main_and_IRQ_stack_verified=False,
        base_pose_cache_capacity=dict(maximum_pose_pair_rows=244,sandman_pose_pair_rows=239,
            sandman_pixels_and_ID_bytes=5736,sandman_free_bytes=5068,cache_implemented=False),
        packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v55:',len(bindings),'bindings;232 guarded row programs; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
