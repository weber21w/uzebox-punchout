#!/usr/bin/env python3
"""Verify exact ASM CF01 against C, real SPI faults and honest integration gap."""
import hashlib,json
from pathlib import Path
from audit_native_row_memo_fit import elf_sections
ROOT=Path(__file__).resolve().parents[1]
def main():
    output=ROOT/'build/native-motion-verification-v107.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(ROOT/path));assert d['passed'],path
        for p,h in d['source_bindings'].items():bind(p,h)
        return d
    prior=report('build/native-motion-verification-v106.json')
    assert not prior['ship_eligible'] and not prior['goal_complete']
    comparisons=[]
    for cc in ('avr','gcc16'):
        d=report(f'build/native-field-reuse-fuzz-{cc}-v107/validation.json')
        old=report(f'build/native-field-reuse-spi-{cc}-v106/validation.json')
        standalone=report(f'build/native-field-reuse-asm-{cc}-v107/validation.json')
        assert standalone['protocol_backend_in_assembly'] and standalone['cases']==d['cases']
        assert standalone['result_sha256']==d['result_sha256'] and len(standalone['transfer_faults'])==48
        assert d['protocol_backend_in_assembly'] and not d['protocol_is_C_reference']
        assert d['actual_AVR_and_kernel_SPI'] and d['source_owner_faults_executed'] and not d['paired_renderer_reuse_integrated']
        assert d['all14_two_buffer_payloads_equal_host_model'] and len(d['cases'])==28 and len(d['transfer_faults'])==48
        assert d['result_sha256']==old['result_sha256']=='1b17587f7019a1aa203df5e9f2f614b0d57e4eaa83f84fcc55e8bfab2fd2a16d'
        assert d['direct_C_ASM_cases']==2616 and sum(d['direct_counts'].values())==2616
        assert d['direct_counts']['Probe:persisted-byte']==802 and d['direct_counts']['Probe:OAM-byte']==256 and d['direct_counts']['Probe:shadow-byte']==211
        assert all(d['direct_counts'][op+':physical-interruption']>0 for op in ('Init','Probe','Prepare','Commit'))
        assert d['Probe_all_hits_below_124440']
        assert all(a['Probe_hit_clocks']<b['Probe_hit_clocks'] for a,b in zip(d['cases'],old['cases']))
        newsecs=elf_sections(bind(ROOT/f'build/native-field-reuse-fuzz-{cc}-v107/field.elf'))
        oldsecs=elf_sections(bind(ROOT/f'build/native-field-reuse-spi-{cc}-v106/field.elf'))
        def flashsize(sections):return sum(len(v[1]) for k,v in sections.items() if k in ('.text','.data'))
        comparisons.append(dict(compiler=cc,direct_cases=d['direct_C_ASM_cases'],direct_counts=d['direct_counts'],direct_sha256=d['direct_sha256'],maximum_stack_bytes=standalone['maximum_stack_bytes'],maximum_C_ASM_comparison_stack_bytes=d['maximum_stack_bytes'],probe_min=min(c['Probe_hit_clocks'] for c in d['cases']),probe_max=max(c['Probe_hit_clocks'] for c in d['cases']),probe_clocks_saved_min=min(b['Probe_hit_clocks']-a['Probe_hit_clocks'] for a,b in zip(d['cases'],old['cases'])),standalone_flash_bytes=flashsize(newsecs),previous_standalone_flash_bytes=flashsize(oldsecs)))
    assert comparisons[0]['direct_sha256']==comparisons[1]['direct_sha256']
    fit=report('build/native-field-reuse-asm-fit-v107.json');assert fit['expected_fit_failure_verified'] and not fit['full_application_fit_verified']
    terminal=json.loads(bind(ROOT/'build/native-field-reuse-terminal-v107.json'));assert terminal['passed'] and terminal['all_final_jobs_terminal']
    bind(ROOT/'docs/native_field_reuse_assembly.md');bind(Path(__file__));bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    result=dict(prior);result.update(passed=True,previous_checkpoint='native-motion-verification-v106.json',previous_goal_turn='progress',current_goal_turn='progress',completed_field_transaction_in_ASM=True,completed_field_transaction_C_ASM_cases_per_compiler=2616,completed_field_transaction_comparisons=comparisons,completed_field_reuse_coupled_link_fails=True,completed_field_probe_integrated=False,all_component_tests_passed=False,goal_complete=False,ship_eligible=False,new_release=False,source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v107:',len(bindings),'current bindings; ASM transaction exact; integrated fit still FAIL; goal ACTIVE / INCOMPLETE')
if __name__=='__main__':main()
