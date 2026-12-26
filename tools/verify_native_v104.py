#!/usr/bin/env python3
"""Verify allocated row memo, ASM invalidation and transactional SPI evidence."""
import hashlib,json,struct
from pathlib import Path
from allocate_native_row_memo import directory
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-motion-verification-v104.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(ROOT/path));assert d['passed'],path
        for p,h in d['source_bindings'].items():bind(p,h)
        return d
    prior=report('build/native-motion-verification-v103.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    allocation=report('build/native-row-memo-allocated-v104/validation.json')
    assert allocation['capacity']==131072 and allocation['profiles']==14 and allocation['new_allocated_bytes']==2264
    assert allocation['minimum_free_bytes']==18527 and not allocation['production_selected'] and not allocation['runtime_integrated']
    for c in allocation['cases']:
        match=c['match'];base=c['address'];new=bind(ROOT/f'build/native-row-memo-allocated-v104/fight-{match:02}.bin',c['sha256'])
        old=bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin')
        layout=json.loads(bind(ROOT/f'build/native-row-memo-allocated-v104/fight-{match:02}.json'))
        oldlayout=json.loads(bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.json'))
        assert len(new)==len(old)==131072 and base//65536==(base+2239)//65536
        assert new[130464:130488]==directory(match,base)
        assert new[base:base+5]==b'RM01\0' and new[base+512:base+2240]==b'\xff'*1728
        for r in oldlayout['regions']:
            assert r in layout['regions'] and new[r['address']:r['address']+r['bytes']]==old[r['address']:r['address']+r['bytes']]
        assert all(a==b or base<=i<base+2240 or 130464<=i<130488 for i,(a,b) in enumerate(zip(old,new)))
        regions=sorted(layout['regions'],key=lambda r:r['address'])
        assert all(a['address']+a['bytes']<=b['address'] for a,b in zip(regions,regions[1:]))
        assert 131072-sum(r['bytes'] for r in regions)==c['free_bytes']
    assert allocation['cases'][11]['free_bytes']==28494
    helper=[];transport=[]
    for cc in ('avr','gcc16'):
        h=report(f'build/native-row-memo-dirty-{cc}-v104/validation.json');helper.append(h)
        assert sum(h['cases_by_kind'].values())==15526 and h['captured_transitions']==14308 and h['unique_captured_pairs']==7654
        assert h['result_sha256']=='c3fb74a5c00af68f9baacb3ebbfa0298adb248d07d8ac6c285695823308deed2'
        assert h['maximum_stack_bytes_C_ASM'][1]==[0,10,10,10,0] and h['ABI_SP_r1_memory_and_readonly_inputs']
        for kind in ('spi','load-spi','load-fuzz'):
            d=report(f'build/native-row-memo-{kind}-{cc}-v104/validation.json')
            assert d['actual_AVR_and_kernel_SPI'] and d['ABI_SP_r1_and_memory_guards'] and not d['intercall_padding_included']
            assert not d['real_IRQ_exclusion_proved'] and not d['current_source_pinning_proved'] and not d['production_row_cache_implemented']
            assert len(d['cases'])==14 and len(d['transfer_faults'])==11 and d['minimum_SPI_write_gap']>=16
            assert d['result_sha256']=='a1f36c241316cc270c0647c6b704ee149e0f3941ea5a2414e59c2103b44d08c9'
            expected=((188612,201446) if cc=='avr' else (184099,195495)) if kind=='spi' else ((173204,159506) if cc=='avr' else (165811,155427))
            assert all((c['cold_clocks'],c['warm_clocks'])==expected for c in d['cases'])
            assert d['maximum_stack_bytes']==(103 if cc=='avr' else 93)
            if kind=='load-fuzz':
                assert d['direct_C_ASM_fuzz_cases']==4096 and d['zero_frame_misses']==5
                assert d['direct_fuzz_statuses']=={'0':3617,'1':283,'2':196}
                assert d['direct_fuzz_sha256']=='3cb9a05ed437fdc25cabb7fef861af79675a2c7a33104a090f638a4805f6bef8'
            transport.append(dict(compiler=cc,kind=kind,cold_clocks=expected[0],warm_clocks=expected[1]))
    host=report('build/native-row-memo-protocol-v104/validation.json')
    assert host['counts']==dict(cold_and_warm_fields=28,changed_field_hits=117,changed_field_misses=27,changed_field_transfers=167,partial_IO_epoch_close_cases=1503,directory_corruptions_rejected=24,header_input_single_byte_corruptions_rejected=467,record_single_byte_corruptions_rejected=12,phase_and_namespace_cases=7)
    assert host['state_bytes']==32 and host['workspace_bytes']==448 and host['failed_fields_force_fresh_on_reentry']
    assert host['result_sha256']=='a1f36c241316cc270c0647c6b704ee149e0f3941ea5a2414e59c2103b44d08c9'
    bind(ROOT/'docs/native_row_memo_foundations.md');bind(Path(__file__))
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    result=dict(prior);result.update(passed=True,previous_checkpoint='native-motion-verification-v103.json',previous_goal_turn='progress',current_goal_turn='progress',
        row_memo_allocated_bytes=2264,row_memo_minimum_free_bytes=18527,row_memo_Sandman_free_bytes=28494,
        row_memo_ASM_helper_cases_per_compiler=15526,row_memo_Load_direct_fuzz_cases_per_compiler=4096,
        row_memo_protocol_fault_cases=1503,row_memo_transport=transport,
        production_row_cache_implemented=False,new_release=False,goal_complete=False,ship_eligible=False,source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n');print('VERIFIED v104:',len(bindings),'current bindings; row memo component PASS; goal ACTIVE / INCOMPLETE')
if __name__=='__main__':main()
