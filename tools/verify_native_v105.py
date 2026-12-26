#!/usr/bin/env python3
"""Verify ASM Begin, checked code placement and executed memo renderer evidence."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-motion-verification-v105.json';output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(ROOT/path));assert d['passed'],path
        for p,h in d['source_bindings'].items():bind(p,h)
        return d
    prior=report('build/native-motion-verification-v104.json');assert not prior['goal_complete'] and not prior['ship_eligible']
    counts=dict(seeded=512,**{'header-input-corruption':467,'header-metadata-corruption':16,'config-boundary':43,'previous-error':4,'ready-boundary':4,'address-boundary':8,'admission-boundary':2,'NULL-argument':4,'payload-interruption':60,'provider-error':11})
    totals=[]
    for cc in ('avr','gcc16'):
        for kind in ('begin-spi','begin-fuzz','packed-begin','packed-load'):
            d=report(f'build/native-row-memo-{kind}-{cc}-v105/validation.json')
            assert len(d['cases'])==14 and len(d['transfer_faults'])==11 and d['actual_AVR_and_kernel_SPI'] and d['ABI_SP_r1_and_memory_guards']
            assert not d['intercall_padding_included'] and not d['timing_gate_proved']
            assert d['result_sha256']=='a1f36c241316cc270c0647c6b704ee149e0f3941ea5a2414e59c2103b44d08c9'
            if kind in ('begin-fuzz','packed-begin'):
                assert d['direct_C_ASM_Begin_cases']==1131 and d['direct_Begin_counts']==counts and d['direct_Begin_recoveries']==71
                assert d['direct_Begin_sha256']=='ff2e44eeda192df596f1d98e1c3039eaf9e2110220aa4a243d8e5faa9958549e'
            if kind=='packed-load':
                assert d['direct_C_ASM_fuzz_cases']==4096 and d['zero_frame_misses']==5
                assert d['direct_fuzz_statuses']=={'0':3617,'1':283,'2':196}
                assert d['direct_fuzz_sha256']=='3cb9a05ed437fdc25cabb7fef861af79675a2c7a33104a090f638a4805f6bef8'
            if kind.startswith('packed-'):assert d['packed_split_and_compact_ASM']
            else:
                expected=(171055,156004) if cc=='avr' else (163409,151292)
                assert all((c['cold_clocks'],c['warm_clocks'])==expected for c in d['cases'])
        for prologues in (False,True):
            stem='native-row-memo-renderer-'+('prologues-' if prologues else '')+cc+'-v105'
            d=report(f'build/{stem}/fit-audit.json')
            assert d['expected_fit_rejection_verified'] and not d['integrated_renderer_linked'] and not d['runtime_verified'] and d['link_returncode']!=0
            assert d['all_eight_calibrated_graphics_input_objects_and_addresses_unchanged']
            assert d['allocated_flash_bytes']==((65400 if cc=='avr' else 65164) if prologues else (67204 if cc=='avr' else 67018))
        build=report(f'build/native-row-memo-packed-{cc}-v105/validation.json')
        assert build['build_only'] and not build['runtime_verified'] and not build['ship_eligible']
        pack=json.loads(bind(ROOT/f'build/native-row-memo-packed-{cc}-v105/packing.json'))
        assert pack['passed'] and pack['all_flash_ranges_nonoverlapping'] and pack['all_eight_calibrated_graphics_sections_exact']
        assert pack['allocated_flash_bytes']==(65350 if cc=='avr' else 65118)
        assert len(pack['attempts'])==3 and pack['attempts'][-1]['link_returncode']==0
        for kind in ('fields','roster','referee'):
            d=report(f'build/native-row-memo-renderer-{kind}-{cc}-v105/validation.json')
            assert d['semantic_memo_renderer_executed'] and d['semantic_hits_still_use_original_checked_command_Push'] and d['explicit_source_tag_and_pixel_eviction_executed']
            assert d['complete_command_and_cache_SPI_equals_C_reference'] and d['native_foreground_Fill_executed'] and not d['field469_verified'] and not d['whole_bout_pacing_verified']
            assert d['fields']=={'fields':3,'roster':84,'referee':12}[kind] and d['matching_rows']==d['fields']*144
            assert all(c['memo_loads']==144 and c['memo_stores']==(0 if c['warm'] else 144) for c in d['fields_tested'])
            assert sum(c['evicted'] for c in d['fields_tested'])==d['fields']//3
            assert len(d['transfer_faults'])==(0 if kind=='fields' else 14)
            if kind=='fields':
                assert [c['prepare_clocks'] for c in d['fields_tested']]==([1274284,415657,939022] if cc=='avr' else [1223514,408525,896572])
            elif kind=='roster':
                assert {(c['match'],c['tired']) for c in d['fields_tested']}=={(m,t) for m in range(14) for t in (0,1)}
                totals.append(dict(compiler=cc,preparations=d['fields'],matching_rows=d['matching_rows'],stack=d['maximum_stack_bytes'],evicted_fields=28))
            else:
                assert {(c['match'],c['tired'],c['snapshot']) for c in d['fields_tested']}=={(13,t,n) for t in (0,1) for n in (146,151)}
    performance=report('build/native-row-memo-performance-v105.json')
    assert performance['complete_fields_equal_previous_semantics_commands_and_metadata'] and len(performance['comparisons'])==4
    assert all(c['summary']['cold']['slower']==c['summary']['cold']['fields'] and c['summary']['warm']['faster']==c['summary']['warm']['fields'] for c in performance['comparisons'])
    terminal=json.loads(bind(ROOT/'build/native-row-memo-terminal-v105.json'))
    assert terminal['passed'] and terminal['all_listed_handles_observed_terminal'] and terminal['all_listed_handles_observed_exit_code']==0
    bind(ROOT/'docs/native_row_memo_begin.md');bind(Path(__file__))
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    result=dict(prior);result.update(passed=True,previous_checkpoint='native-motion-verification-v104.json',previous_goal_turn='progress',current_goal_turn='progress',
        row_memo_Begin_in_ASM=True,row_memo_Begin_direct_cases_per_compiler=1131,row_memo_packed_Load_direct_cases_per_compiler=4096,
        row_memo_renderer_component_linked=True,row_memo_renderer_component_executed=True,row_memo_renderer_comparisons=totals,
        row_memo_selected_warm_fields_all_faster=True,row_memo_selected_cold_fields_all_slower=True,
        row_memo_real_changing_field_transitions_verified=False,row_memo_all_capacities_and_callbacks_verified=False,
        row_memo_renderer_component_flash_bytes=[65350,65118],production_row_cache_implemented=False,
        all_component_tests_passed=False,all_selected_functional_component_tests_passed=True,
        new_release=False,goal_complete=False,ship_eligible=False,source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n');print('VERIFIED v105:',len(bindings),'current bindings; memo renderer component PASS; full goal ACTIVE / INCOMPLETE')
if __name__=='__main__':main()
