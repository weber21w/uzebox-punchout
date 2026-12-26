#!/usr/bin/env python3
"""Verify paired full renderer, packet guards and standalone field-reuse proof."""
import hashlib,json
from pathlib import Path
from allocate_native_field_reuse import directory
from audit_native_row_memo_fit import elf_sections
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-motion-verification-v106.json';output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(ROOT/path));assert d['passed'],path
        for p,h in d['source_bindings'].items():bind(p,h)
        return d
    prior=report('build/native-motion-verification-v105.json');assert not prior['goal_complete'] and not prior['ship_eligible']
    allocations=report('build/native-field-reuse-allocated-v106/validation.json')
    assert allocations['capacity']==131072 and allocations['profiles']==14 and allocations['new_allocated_bytes']==1688 and allocations['minimum_free_bytes']==19103
    assert allocations['cases'][11]['free_bytes']==29070
    for c in allocations['cases']:
        m=c['match'];base=c['address'];new=bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{m:02}.bin',c['sha256']);old=bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{m:02}.bin')
        layout=json.loads(bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{m:02}.json'));previous=json.loads(bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{m:02}.json'))
        assert len(new)==len(old)==131072 and base//65536==(base+1663)//65536 and new[130464:130488]==directory(m,base)
        assert new[base:base+5]==new[base+832:base+837]==b'CF01\0'
        assert all(a==b or base<=i<base+1664 or 130464<=i<130488 for i,(a,b) in enumerate(zip(old,new)))
        for r in previous['regions']:assert r in layout['regions'] and new[r['address']:r['address']+r['bytes']]==old[r['address']:r['address']+r['bytes']]
        regions=sorted(layout['regions'],key=lambda r:r['address']);assert all(a['address']+a['bytes']<=b['address'] for a,b in zip(regions,regions[1:]))
    summaries=[]
    for cc in ('avr','gcc16'):
        build=report(f'build/native-paired-renderer-{cc}-v106/validation.json');assert build['build_only'] and not build['runtime_verified']
        ref=report(f'build/native-pair-command-reference-{cc}-v106/validation.json');assert ref['all_C_Push_emit_probe_fill']
        fit=json.loads(bind(ROOT/f'build/native-paired-renderer-{cc}-v106/fit.json'));assert fit['passed'] and fit['all_flash_ranges_nonoverlapping'] and fit['all_eight_graphics_sections_exact']
        assert fit['allocated_flash_bytes']==(63916 if cc=='avr' else 63972)
        a=elf_sections(bind(ROOT/f'build/native-paired-renderer-{cc}-v106/rows.elf'));b=elf_sections(bind(ROOT/f'build/native-table-byte-{cc}-v102/rows.elf'))
        for name in ('.native_solo_font','.native_solo_map','.native_solo_bridge','.native_edge_font','.native_edge_map','.native_referee_font','.native_referee_map','.native_referee_bridge'):assert a[name]==b[name]
        stack=[]
        for suite,n,expected_stack in (('roster',112,239 if cc=='avr' else 240),('referee',16,274 if cc=='avr' else 289)):
            d=report(f'build/native-paired-renderer-{suite}-{cc}-v106/validation.json')
            assert d['paired_source_ownership'] and d['wrong_front_buffer_rejected_before_SPI'] and d['old_front_sources_commands_unchanged'] and d['actual_combined_publication_executed'] and d['independent_C_Push_emit_probe_fill']
            assert d['complete_command_and_cache_SPI_equals_C_reference'] and d['fields']==n and d['matching_rows']==n*144 and len(d['transfer_faults'])==21
            assert d['maximum_stack_bytes']==expected_stack and not d['field469_verified'] and not d['whole_bout_pacing_verified']
            assert all(c['old_front_unchanged'] and c['publication_verified'] for c in d['fields_tested'])
            assert sum(c['source_pool_warm'] for c in d['fields_tested'])==n//2
            if suite=='roster':assert {(c['match'],c['tired'],c['buffer']) for c in d['fields_tested']}=={(m,t,b) for m in range(14) for t in (0,1) for b in (0,1)}
            else:assert {(c['match'],c['snapshot'],c['tired']) for c in d['fields_tested']}=={(13,n,t) for n in (146,151) for t in (0,1)}
            stack.append(expected_stack)
        guards=report(f'build/native-pair-segment-guards-{cc}-v106/validation.json')
        assert guards['cases']==968 and guards['all14_both_owners'] and guards['mutable_regions_per_segment']==7 and guards['independent_C_pair_result_and_trace_match']
        assert guards['cases_by_kind']=={'valid':28,'directory-invalid':84,'mutable-alias':714,'bad-begin':34,'zero-size':34,'bank-cross':34,'logical-overrun':34,'packet-physical-overlap':6}
        assert guards['packet_segments']=={str(m):2 if m in (2,9,12) else 1 for m in range(14)}
        assert guards['result_sha256']=='9ad33873ceedf56898af6ed05711929930b46446e94b3c6d441848a84660ec9c'
        spi=report(f'build/native-field-reuse-spi-{cc}-v106/validation.json')
        assert spi['actual_AVR_and_kernel_SPI'] and spi['source_owner_faults_executed'] and spi['all14_two_buffer_payloads_equal_host_model'] and not spi['paired_renderer_reuse_integrated']
        assert len(spi['cases'])==28 and len(spi['transfer_faults'])==48 and spi['maximum_stack_bytes']==142
        assert spi['Probe_all_hits_below_124440'] and all(c['Probe_hit_clocks']<124440 for c in spi['cases'])
        assert spi['result_sha256']=='1b17587f7019a1aa203df5e9f2f614b0d57e4eaa83f84fcc55e8bfab2fd2a16d'
        summaries.append(dict(compiler=cc,paired_component_flash=fit['allocated_flash_bytes'],preparations=128,matching_rows=18432,stack=stack,field_probe_min=min(c['Probe_hit_clocks'] for c in spi['cases']),field_probe_max=max(c['Probe_hit_clocks'] for c in spi['cases'])))
    model=report('build/native-field-reuse-protocol-v106/validation.json')
    assert model['cold_and_hit_pairs']==28 and model['state_bytes']==12 and model['work_bytes']==448
    assert model['Probe_transfers']==14 and model['PrepareCommit_transfers']==19 and model['partial_IO_epoch_close_owner_cases']==396
    assert model['persisted_corruptions_prevented_hits']==802 and model['changed_OAM_bytes']==256 and model['changed_shadow_bytes']==211 and model['changed_lease_bytes']==288 and model['directory_corruptions']==24
    assert model['result_sha256']=='1b17587f7019a1aa203df5e9f2f614b0d57e4eaa83f84fcc55e8bfab2fd2a16d'
    potential=report('build/native-field-reuse-potential-v106.json');assert potential['fields']==14336 and potential['alternating_buffer_input_hits']==5902 and potential['consecutive_input_repeats']==9068
    assert potential['result_sha256']=='26a467cc4497c2a94fa1751179ebe57a0d855a4c4f19c95720e4607eaaf826af' and not potential['actual_renderer_reuse_executed']
    failure=report('build/native-field-reuse-fit-v106.json');assert failure['expected_fit_failure_verified'] and not failure['full_application_fit_verified']
    assert [c['allocated_flash_bytes'] for c in failure['cases']]==[68870,68550] and all(not c['integrated_reuse_executed'] and not c['integrated_reuse_linked'] for c in failure['cases'])
    terminal=json.loads(bind(ROOT/'build/native-paired-field-terminal-v106.json'));assert terminal['passed'] and terminal['all_final_runtime_sources_frozen']
    bind(ROOT/'docs/native_paired_field_reuse.md');bind(Path(__file__));bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    result=dict(prior);result.update(passed=True,previous_checkpoint='native-motion-verification-v105.json',previous_goal_turn='progress',current_goal_turn='progress',
        full_row_renderer_on_paired_source_buffers=True,paired_renderer_preparations_per_compiler=128,paired_renderer_matching_rows_per_compiler=18432,paired_packet_guard_cases_per_compiler=968,
        completed_field_reuse_allocated_bytes=1688,completed_field_probe_actual_AVR_SPI=True,completed_field_probe_integrated=False,completed_field_reuse_coupled_link_fails=True,
        completed_field_reuse_critical_ASM=False,paired_renderer_comparisons=summaries,
        production_row_cache_implemented=False,all_component_tests_passed=False,goal_complete=False,ship_eligible=False,new_release=False,source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n');print('VERIFIED v106:',len(bindings),'current bindings; paired renderer/probe components PASS; integrated reuse fit FAIL; full goal ACTIVE / INCOMPLETE')
if __name__=='__main__':main()
