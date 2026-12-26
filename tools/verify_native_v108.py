#!/usr/bin/env python3
"""Verify exact lookup ASM, real full paired fields, graphics and remaining gap."""
import hashlib,json
from pathlib import Path
from audit_native_row_memo_fit import elf_sections
ROOT=Path(__file__).resolve().parents[1]
def main():
    output=ROOT/'build/native-motion-verification-v108.json';output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(ROOT/path));assert d['passed'],path
        for p,h in d['source_bindings'].items():bind(p,h)
        return d
    prior=report('build/native-motion-verification-v107.json');assert not prior['ship_eligible'] and not prior['goal_complete']
    direct=[];paired=[]
    for cc in ('avr','gcc16'):
        d=report(f'build/native-row-lookup-asm-{cc}-v108/validation.json')
        assert d['actual_AVR_kernel_SPI'] and d['exact_original_C_lookup_and_extended'] and d['profiles']==14 and d['cases']==4399
        assert d['counts']['allocated-query']==1792 and d['counts']['extended-solo']==336 and d['counts']['extended-occlusion']==1344
        assert d['counts']['entry-flags']==256 and d['counts']['fine-boundary']==256 and d['counts']['provider-failure']==7 and d['counts']['provider-beyond-end']==5 and d['counts']['epoch-retry']==7
        assert all(d['counts'][name]==1 for name in ('structured-valid','structured-vector','structured-exception-fallback','structured-blank'))
        direct.append(dict(compiler=cc,cases=d['cases'],result_sha256=d['result_sha256'],maximum_stack_bytes=d['maximum_stack_bytes']))
        b=report(f'build/native-lookup-paired-{cc}-v108/validation.json');assert b['build_only'] and not b['runtime_verified']
        fit=json.loads(bind(ROOT/f'build/native-lookup-paired-{cc}-v108/fit.json'));assert fit['passed'] and fit['all_flash_ranges_nonoverlapping'] and fit['all_eight_graphics_sections_exact']
        assert fit['allocated_flash_bytes']==(63076 if cc=='avr' else 63298)
        a=elf_sections(bind(ROOT/f'build/native-lookup-paired-{cc}-v108/rows.elf'));old=elf_sections(bind(ROOT/f'build/native-table-byte-{cc}-v102/rows.elf'))
        for name in ('.native_solo_font','.native_solo_map','.native_solo_bridge','.native_edge_font','.native_edge_map','.native_referee_font','.native_referee_map','.native_referee_bridge'):assert a[name]==old[name]
        summaries=[]
        for suite,n in (('roster',112),('referee',16)):
            r=report(f'build/native-lookup-paired-{suite}-{cc}-v108/validation.json')
            assert r['paired_source_ownership'] and r['wrong_front_buffer_rejected_before_SPI'] and r['old_front_sources_commands_unchanged'] and r['actual_combined_publication_executed'] and r['independent_C_Push_emit_probe_fill']
            assert r['complete_command_and_cache_SPI_equals_C_reference'] and r['fields']==n and r['matching_rows']==n*144 and len(r['transfer_faults'])==21
            assert not r['field469_verified'] and not r['whole_bout_pacing_verified']
            summaries.append(dict(suite=suite,preparations=n,matching_rows=n*144,maximum_stack_bytes=r['maximum_stack_bytes']))
        paired.append(dict(compiler=cc,allocated_flash_bytes=fit['allocated_flash_bytes'],tests=summaries))
    assert direct[0]['result_sha256']==direct[1]['result_sha256']
    performance=report('build/native-lookup-performance-v108.json')
    for c in performance['cases']:assert c['all_commands_semantics_field_and_SPI_traffic_unchanged'] and len(c['fields'])==128 and not c['all_preparations_within_124440']
    fit=report('build/native-lookup-fit-v108.json');assert fit['expected_fit_failure_verified'] and not fit['full_application_fit_verified']
    assert [c['allocated_flash_bytes'] for c in fit['cases']]==[66388,66486,66670,66030]
    terminal=json.loads(bind(ROOT/'build/native-lookup-terminal-v108.json'));assert terminal['passed'] and terminal['all_final_jobs_terminal']
    bind(ROOT/'docs/native_row_lookup_assembly.md');bind(Path(__file__));bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    result=dict(prior);result.update(passed=True,previous_checkpoint='native-motion-verification-v107.json',previous_goal_turn='progress',current_goal_turn='progress',row_lookup_and_extended_in_assembly=True,row_lookup_C_ASM_cases_per_compiler=4399,row_lookup_comparisons=direct,row_lookup_paired_full_field_comparisons=paired,row_lookup_full_field_performance=performance['cases'],completed_field_reuse_coupled_link_fails=True,completed_field_probe_integrated=False,all_component_tests_passed=False,goal_complete=False,ship_eligible=False,new_release=False,source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n');print('VERIFIED v108:',len(bindings),'current bindings; lookup ASM/full fields PASS; CF01 fit still FAIL; goal ACTIVE / INCOMPLETE')
if __name__=='__main__':main()
