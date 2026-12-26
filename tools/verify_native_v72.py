#!/usr/bin/env python3
"""Bind stable image allocation and AVR validation, preserving pixel failures."""
import hashlib,json
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v72.json';bindings={}
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        assert bindings.get(str(path.resolve()),actual)==actual,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path,expected=True):
        value=json.loads(bind(path));assert value['passed']==expected,path
        for p,h in value['source_bindings'].items():bind(Path(p),h)
        return value
    prior=report(ROOT/'build/native-motion-verification-v71.json')
    allocation=report(ROOT/'build/native-stable-foreground-allocated-v72/validation.json')
    assert allocation['profiles']==14 and allocation['capacity']==131072 and allocation['minimum_free_bytes']==458
    assert allocation['replaced_FG_IDs']==allocation['new_records']==116 and allocation['maximum_segments']==3
    for key in ('all_old_source_IDs_and_decoded_bytes_retained','NR52_ROM_audio_palettes_unchanged',
        'foreground_normal_tired_pixels_identical','source_origins_and_acceptance_domains_unchanged','packet_literals_directly_readable'):
        assert allocation[key],key
    host=report(ROOT/'build/native-stable-fight-rows-host-v72/validation.json')
    assert host['stable_foreground'] and host['actual_FG64_resolver'] and host['rows']==32256 and host['unresolved_rows']==0
    targeted=report(ROOT/'build/native-stable-fight-pixels-v72/validation.json',False)
    pixels=report(ROOT/'build/native-stable-all-fight-pixels-v72/validation.json',False)
    assert targeted['rows']==1884 and targeted['pixel_mismatches']==10
    assert Counter(c['kind'] for c in targeted['failures'])==dict(unrepresented_fixed_background_edge=10)
    assert pixels['rows']==32256 and pixels['pixel_mismatches']==1696
    kinds=Counter(c['kind'] for c in pixels['failures'])
    assert kinds==dict(unrepresented_fixed_background_edge=1120,unclassified=576)
    comparisons=[]
    for cc in ('avr','gcc16'):
        rows=report(ROOT/f'build/native-stable-fight-rows-{cc}-v72/validation.json')
        stage=report(ROOT/f'build/native-stable-foreground-stage-{cc}-v72/validation.json')
        sequence=report(ROOT/f'build/native-stable-foreground-sequence-{cc}-v72/validation.json')
        source=report(ROOT/f'build/native-stable-source-video-{cc}-v72/validation.json')
        init=report(ROOT/f'build/native-stable-source-init-{cc}-v72/validation.json')
        get=report(ROOT/f'build/native-stable-get-differentials-{cc}-v72/validation.json')
        assert rows['rows']==rows['accepted_rows']==1008 and rows['rejected_rows']==0
        assert rows['transfer_faults']==2 and rows['invalid_inputs']==13 and rows['stable_foreground']
        assert rows['ABI_and_memory_guards'] and rows['unchanged_SPI_image_and_OAM']
        assert stage['stable_foreground'] and stage['multiple_PT52_segments']
        assert sequence['fields']==1792 and sequence['full_fallback_comparisons']==140
        assert sequence['unique_scalar_tables']==582 and sequence['patched_rows']==51120
        assert sequence['all432_bytes_compared_per_field'] and sequence['exact_changed_row_write_set_verified']
        assert sequence['IRQ_work_overwrite_and_epoch_wrap'] and sequence['unchanged_SPI_and_OAM_verified']
        assert init['valid_owners']==28 and init['malformed_directories']==1052 and init['invalid_arguments']==168
        assert init['actual_transfer_faults']==888 and init['destination_atomic_on_failure'] and init['reader_work_SPI_unchanged']
        assert get['Get_differentials']==3584 and get['actual_transfer_faults']==168 and get['full_SPI_trace_and_pixels_identical']
        assert source['assembly_sealed_Get'] and source['real_AVR_source_cache_and_ISR']
        for value in (rows,stage,sequence,source,init,get):
            assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
        comparisons.append(dict(compiler=cc,source_Init_stack=init['maximum_component_stack_bytes'],
            foreground_sequence_stack=sequence['maximum_component_stack_bytes'],
            foreground_sequence_worst_clocks=sequence['maximum_clocks'],
            Sandman_row_preparation=rows['Sandman_single_color_field_attempts']))
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for p in (Path(__file__),ROOT/'docs/native_stable_foreground.md'):bind(p)
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    result=dict(passed=True,all_component_tests_passed=False,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v71.json',previous_goal_turn='progress',
        current_goal_turn='progress',release_sha256=prior['release_sha256'],capacity=131072,minimum_free_bytes=458,
        stable_foreground_allocated=True,all_original_source_origins_retained=True,
        all_116_tired_foreground_aliases_removed=True,multiple_packet_segments_runtime_validated=True,
        expanded_pixel_rows=32256,remaining_composed_pixel_mismatches=dict(kinds),
        all_performance_critical_elements_in_assembly=False,full_native_frontend_integrated=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False,field469_handoff_verified=False,whole_bout_pacing_verified=False,
        whole_game_preparation_deadline_verified=False,original_native_composited_fight_pixels_verified=False,
        comparisons=comparisons,packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v72:',len(bindings),'bindings; stable foreground fits all14; expanded pixel gate FAILS1696; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
