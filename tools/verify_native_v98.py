#!/usr/bin/env python3
"""Bind exact callback dispatch, stack savings and remaining whole-target gaps."""
import hashlib
import json
from pathlib import Path
import subprocess
from avr_tools import tool
from pose_avr_test_cpu import load
ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v98.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert h is None or h==digest,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(path));assert d['passed'],path
        for p,h in d['source_bindings'].items():bind(p,h)
        return d
    def identity(c):return tuple(c[k] for k in ('match','tired','snapshot_file','snapshot','warm','buffer','wide','capacity'))
    def compare(value,old):
        previous={identity(c):c for c in old['fields_tested']};deltas=[]
        for c in value['fields_tested']:
            p=previous[identity(c)]
            assert all(c[k]==p[k] for k in ('command_sha256','semantic_sha256','field','SPI_traffic'))
            assert sum(c['instruction_profile'].values())==c['prepare_clocks']
            assert sum(c[k] for k in ('entry_clocks','foreground_clocks','begin_clocks','stage_clocks','consume_clocks'))==c['prepare_clocks']
            assert c['prepare_clocks']>124440
            assert c['foreground_table_writes']==(0 if c['warm'] else 683)
            deltas.append(c['prepare_clocks']-p['prepare_clocks'])
        assert deltas and max(deltas)<0,deltas
        return deltas
    prior=report(ROOT/'build/native-motion-verification-v97.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    for p in ('src/NativeFightStreamDispatch.s','tools/build_native_dispatch_stream_avr.py',
              'tools/test_native_dispatch_callback.py','tools/test_native_dispatch_faults.py','docs/native_callback_dispatch.md'):
        bind(ROOT/p)
    bind(Path(__file__));values={};comparisons=[]
    for cc,flash,text,extent,callback,stack,refstack,unitstack,cold,warm in (
        ('avr',64160,28852,65298,0xfd64,238,273,[25,29],1089310,440777),
        ('gcc16',63808,28970,64898,0xfbd4,234,288,[19,24],1052653,440179),
    ):
        folder=ROOT/f'build/native-dispatch-stream-{cc}-v98';build=report(folder/'validation.json')
        assert build['build_only'] and not build['runtime_verified'] and not build['ship_eligible']
        elf=folder/'rows.elf';bind(elf);binary=bind(folder/'rows.bin')
        oldfolder=ROOT/f'build/native-class-stream-{cc}-v97';oldbinary=bind(oldfolder/'rows.bin')
        _,ns=load(elf);_,os=load(oldfolder/'rows.elf')
        assert ns['PO_NativeFightStream_VisitAsm']==os['PO_NativeFightStream_VisitAsm']==callback
        assert len(binary)==extent and len(oldbinary)==extent+10 and len(binary)<=65536
        assert len(binary)-callback==430 and len(oldbinary)-callback==440
        # Every original byte outside the callback is unchanged. This also
        # binds the prior field/public-row fuzz to exactly unchanged code.
        assert binary[:callback]==oldbinary[:callback]
        sections={}
        for line in subprocess.check_output([tool('avr-size'),'-A',str(elf)],text=True).splitlines():
            r=line.split()
            if len(r)==3 and r[0].startswith('.'):sections[r[0]]=(int(r[1]),int(r[2]))
        assert sections['.text'][0]==text
        assert sum(n for name,(n,at) in sections.items() if name in ('.text','.data') or name.startswith('.native_'))==flash
        assert sections['.data'][0]==2 and sections['.bss'][0]==35 and not sections.get('.eeprom',(0,0))[0]
        regions=sorted((at,at+n,name) for name,(n,at) in sections.items() if name=='.text' or name.startswith('.native_'))
        assert all(a[1]<=b[0] for a,b in zip(regions,regions[1:])),regions
        symbols=subprocess.check_output([tool('avr-nm'),str(elf)],text=True)
        assert 'PO_NativeSourceCache_Write' in symbols
        assert 'PO_NativeDirectCommands_Publish' not in symbols and 'PO_NativeFightStream_VisitSaved' not in symbols
        assert 'PO_NativeDirectCommands_PushReference' not in symbols
        assert all(line.split()[-1] in ('__eeprom_end','__EEPROM_REGION_LENGTH__')
            for line in symbols.splitlines() if 'eeprom' in line.lower())
        roster_old=report(ROOT/f'build/native-class-roster-{cc}-v97/validation.json');deltas={}
        for suite,fields,rows,peak,faults in (
            ('roster',56,8064,stack,14),('referee',8,1152,refstack,14),('bus',2,288,stack,14),
            ('guards',2,288,stack,96),('packed',2,288,stack,14),('instructions',2,288,stack,16),
            ('callbacks',2,288,stack,63),('reuse-faults',2,288,stack,4),('leaf-faults',2,288,stack,2),
        ):
            d=report(ROOT/f'build/native-dispatch-{suite}-{cc}-v98/validation.json');values[cc,suite]=d
            old=roster_old if suite=='leaf-faults' else report(ROOT/f'build/native-class-{suite}-{cc}-v97/validation.json')
            assert d['fields']==fields and d['matching_rows']==rows and d['maximum_stack_bytes']==peak
            assert len(d['transfer_faults'])==faults and d['streaming_without_compact_plan']
            assert d['complete_command_and_cache_SPI_equals_C_reference'] and d['native_foreground_Fill_executed']
            assert not d['foreground_table_supplied_by_oracle'] and not d['ship_eligible']
            assert not d['field469_verified'] and not d['whole_bout_pacing_verified']
            if suite in ('roster','referee','bus','reuse-faults','leaf-faults'):
                assert d['exact_class_reuse_predicate_observed'] and d['no_classification_or_key_build_on_reuse']
                assert all(c['class_rows_reused']==125 for c in d['fields_tested'])
            deltas[suite]=compare(d,old)
        assert [c['prepare_clocks'] for c in values[cc,'bus']['fields_tested']]==[cold,warm]
        assert [c['SPI_traffic']['transfers'] for c in values[cc,'bus']['fields_tested']]==[13994,4266]
        assert values[cc,'leaf-faults']['transfer_faults']==[
            dict(phase='dispatch-leaf-return',y=81,event=e) for e in ('epoch','close')]
        cap=report(ROOT/f'build/native-dispatch-capacities-{cc}-v98/validation.json')
        oldcap=report(ROOT/f'build/native-class-capacities-{cc}-v97/validation.json')
        assert cap['capacities']==list(range(10,251,10)) and cap['fields']==50
        assert cap['matching_rows']==7200 and cap['transfer_failures']==350 and cap['configured_batch_tail_canaries']
        for a,b in zip(cap['cases'],oldcap['cases']):
            assert a['capacity']==b['capacity'] and a['maximum_stack_bytes']==stack
            compare(a,b)
        unit=report(ROOT/f'build/native-dispatch-unit-{cc}-v98/validation.json')
        assert (unit['cases'],unit['rejections'],unit['seed'])==(11837,7673,0x4699101)
        assert unit['cases_by_kind']=={'capacity-row':7200,'boundary':141,'SPI-fault':300,'read-range':100,'seeded-fuzz':4096}
        assert unit['executed_v97_and_new_ASM_callbacks'] and not unit['original_v90_C_callback_executed']
        assert unit['phase1_uses_unready_Push_fixture'] and unit['all_25_capacities_all_144_rows_both_phases']
        assert unit['complete_private_RAM_and_SPI_differential'] and unit['ABI_and_canaries']
        assert unit['maximum_stack_bytes']==unitstack and unit['total_callback_clocks'][0]<unit['total_callback_clocks'][1]
        assert unit['result_sha256']=='c942426d477bb126a41e19cd7769ec2a0119bb0c19012645915b4b13ab1d3550'
        comparisons.append(dict(compiler=cc,loaded_section_bytes=flash,text_bytes=text,binary_extent=extent,
            roster_stack=stack,referee_stack=refstack,direct_callback_stack_new_old=unitstack,
            Sandman_cold_clocks=cold,Sandman_warm_clocks=warm,
            roster_delta_range=[min(deltas['roster']),max(deltas['roster'])],
            referee_delta_range=[min(deltas['referee']),max(deltas['referee'])],
            slowest_selected_referee_clocks=max(c['prepare_clocks'] for c in values[cc,'referee']['fields_tested'])))
    for suite in ('roster','referee','bus','guards','packed','instructions','callbacks','reuse-faults','leaf-faults'):
        a,b=values['avr',suite],values['gcc16',suite]
        assert [(identity(c),c['command_sha256'],c['semantic_sha256'],c['field'],c['SPI_traffic']) for c in a['fields_tested']]==[
            (identity(c),c['command_sha256'],c['semantic_sha256'],c['field'],c['SPI_traffic']) for c in b['fields_tested']]
        assert a['transfer_faults']==b['transfer_faults']
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(prior)
    result.update(passed=True,previous_checkpoint='native-motion-verification-v97.json',
        previous_goal_turn='progress',current_goal_turn='progress',goal_complete=False,ship_eligible=False,new_release=False,
        leaf_cached_stream_callback_in_assembly=True,reduced_callback_frames=True,callback_bytes_saved=10,
        callback_differential_cases_per_compiler=11837,extra_callback_leaf_epoch_close_faults_per_compiler=2,
        unchanged_code_outside_callback_byte_verified=True,
        preparation_fields_per_compiler=128,preparation_rows_per_compiler=18432,preparation_failures_per_compiler=587,
        all_selected_main_cases_faster=True,new_static_buffers=0,new_SPI_allocation_bytes=0,additional_caller_callback_state_bytes=0,
        all_timing_gates_passed=False,full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False,field469_handoff_verified=False,whole_bout_pacing_verified=False,
        comparisons=comparisons,source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v98:',len(bindings),'bindings; exact reduced-frame callback PASS; deadline unmet; goal ACTIVE / INCOMPLETE')

if __name__=='__main__':main()
