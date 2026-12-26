#!/usr/bin/env python3
"""Bind native ASM staging, direct C differential fuzz and full preparations."""
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool
from generate_native_plan_assembly import generate

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v91.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings={}
    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert expected is None or digest==expected,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for path,digest in value['source_bindings'].items():bind(path,digest)
        return value
    def identity(case):
        return {k:case[k] for k in ('match','tired','snapshot_file','snapshot','warm','buffer',
            'wide','capacity','command_sha256','semantic_sha256','field')}
    def case_profile(case):
        assert sum(case['instruction_profile'].values())==case['prepare_clocks']
        assert sum(case[k] for k in ('entry_clocks','foreground_clocks','begin_clocks',
                                   'stage_clocks','consume_clocks'))==case['prepare_clocks']
        assert case['foreground_table_writes']==(0 if case['warm'] else 683)
        assert case['prepare_clocks']>124440
    prior=report(ROOT/'build/native-motion-verification-v90.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    assert bind(ROOT/'src/NativeFightPlanAssembly.c').decode()==generate()
    for name in ('NativeFightPlanVisit.s','NativeFightPlanVisitABI.c'):bind(ROOT/'src'/name)
    for name in ('generate_native_plan_assembly.py','build_native_plan_assembly_avr.py',
                 'test_native_plan_visit_avr.py'):bind(ROOT/'tools'/name)
    bind(Path(__file__));bind(ROOT/'docs/native_plan_visit_assembly.md')
    values={};comparisons=[]
    for cc,flash,extent,text,stack,refstack,coldclocks,warmclocks,unitstack in (
        ('avr',63976,65528,28296,206,283,1340726,692191,[29,45]),
        ('gcc16',63546,65128,28390,211,299,1297521,684942,[23,34]),
    ):
        folder=ROOT/f'build/native-plan-assembly-{cc}-v91'
        build=report(folder/'validation.json')
        assert build['build_only'] and not build['runtime_verified'] and not build['ship_eligible']
        elf=folder/'rows.elf';bind(elf);binary=bind(folder/'rows.bin')
        assert len(binary)==extent<=65536
        oldbinary=bind(ROOT/f'build/native-batched-prepare-{cc}-v90/rows.bin')
        sections={}
        for line in subprocess.check_output([tool('avr-size'),'-A',str(elf)],text=True).splitlines():
            row=line.split()
            if len(row)==3 and row[0].startswith('.'):sections[row[0]]=(int(row[1]),int(row[2]))
        assert sections['.text'][0]==text
        assert sum(n for name,(n,at) in sections.items()
            if name in ('.text','.data') or name.startswith('.native_'))==flash
        assert sections['.data'][0]==2 and sections['.bss'][0]==35
        assert not sections.get('.eeprom',(0,0))[0] and '.native_plan_reference' not in sections
        regions=sorted((at,at+n,name) for name,(n,at) in sections.items()
                       if name=='.text' or name.startswith('.native_'))
        assert all(a[1]<=b[0] for a,b in zip(regions,regions[1:])),regions
        for name,(n,at) in sections.items():
            if name.startswith('.native_') and not name.startswith('.native_fg_'):
                assert binary[at:at+n]==oldbinary[at:at+n],name
        symbols=subprocess.check_output([tool('avr-nm'),str(elf)],text=True)
        assert 'PO_NativeFightPlan_VisitAsm' in symbols and 'PO_NativeFightPrepare_Run' in symbols
        assert 'PO_NativeDirectCommands_PushReference' not in symbols
        assert 'PO_NativeDirectCommands_Publish' not in symbols
        assert not any(line.split()[-1]=='visit' for line in symbols.splitlines())
        assert all(line.split()[-1] in ('__eeprom_end','__EEPROM_REGION_LENGTH__')
            for line in symbols.splitlines() if 'eeprom' in line.lower())
        for suite,fields,rows,expected_stack,faults in (
            ('roster',56,8064,stack,12),('referee',8,1152,refstack,12),
            ('bus',2,288,stack,12),('guards',2,288,stack,18),
        ):
            value=report(ROOT/f'build/native-plan-assembly-{suite}-{cc}-v91/validation.json')
            old=report(ROOT/f'build/native-batched-{suite}-{cc}-v90/validation.json')
            values[cc,suite]=value
            assert value['fields']==fields and value['matching_rows']==rows
            assert value['maximum_stack_bytes']==expected_stack and len(value['transfer_faults'])==faults
            for key in ('complete_command_and_cache_SPI_equals_C_reference',
                'real_staging_and_compact_consume','same_epoch_restage_verified',
                'native_foreground_Fill_executed','native_exact_input_foreground_cache_hits',
                'complete_preparation_instruction_profile'):assert value[key],(suite,key)
            for key in ('foreground_table_supplied_by_oracle','native_frontend_integrated',
                'field469_verified','whole_bout_pacing_verified','full_preparation_deadline_verified',
                'ship_eligible'):assert not value[key],(suite,key)
            assert list(map(identity,value['fields_tested']))==list(map(identity,old['fields_tested']))
            for case in value['fields_tested']:case_profile(case)
            if suite=='bus':
                assert [c['prepare_clocks'] for c in value['fields_tested']]==[coldclocks,warmclocks]
                assert [c['SPI_traffic'] for c in value['fields_tested']]==[c['SPI_traffic'] for c in old['fields_tested']]
                assert all(c['instruction_profile']['PO_NativeFightPlan_VisitAsm']==56968 for c in value['fields_tested'])
        capacities=report(ROOT/f'build/native-plan-assembly-capacities-{cc}-v91/validation.json')
        oldcaps=report(ROOT/f'build/native-batched-capacities-{cc}-v90/validation.json')
        values[cc,'capacities']=capacities
        assert capacities['capacities']==list(range(10,251,10))
        assert capacities['fields']==50 and capacities['matching_rows']==7200
        assert capacities['transfer_failures']==300 and capacities['configured_batch_tail_canaries']
        for new,old in zip(capacities['cases'],oldcaps['cases']):
            assert new['capacity']==old['capacity'] and new['maximum_stack_bytes']==stack
            assert list(map(identity,new['fields_tested']))==list(map(identity,old['fields_tested']))
            assert [c['SPI_traffic'] for c in new['fields_tested']]==[c['SPI_traffic'] for c in old['fields_tested']]
            for case in new['fields_tested']:case_profile(case)
        unit=report(ROOT/f'build/native-plan-visit-{cc}-v91/validation.json');values[cc,'unit']=unit
        assert unit['cases']==11862 and unit['rejections']==3130 and unit['seed']==0x4699101
        assert unit['cases_by_kind']=={'capacity-row':7200,'boundary':141,'SPI-fault':300,
            'read-range':100,'write-range':25,'seeded-fuzz':4096}
        assert unit['original_v90_C_callback_executed'] and unit['all_25_capacities_all_144_rows_both_phases']
        assert unit['complete_private_RAM_and_SPI_differential'] and unit['ABI_and_canaries']
        assert unit['maximum_stack_bytes']==unitstack
        assert unit['result_sha256']=='506589d270e2822e3f41478e3a75f87e532f9d1abd69627d47462e5ef55cdcd3'
        comparisons.append(dict(compiler=cc,loaded_section_bytes=flash,binary_extent=extent,
            roster_stack=stack,referee_stack=refstack,callback_stack_ASM_C=unitstack,
            Sandman_cold_clocks=coldclocks,Sandman_warm_clocks=warmclocks,
            slowest_selected_referee_clocks=max(c['prepare_clocks'] for c in values[cc,'referee']['fields_tested'])))
    for suite in ('roster','referee','bus','guards'):
        assert list(map(identity,values['avr',suite]['fields_tested']))==list(map(identity,values['gcc16',suite]['fields_tested']))
        assert values['avr',suite]['transfer_faults']==values['gcc16',suite]['transfer_faults']
    for a,b in zip(values['avr','capacities']['cases'],values['gcc16','capacities']['cases']):
        assert a['capacity']==b['capacity']
        assert list(map(identity,a['fields_tested']))==list(map(identity,b['fields_tested']))
        assert [c['SPI_traffic'] for c in a['fields_tested']]==[c['SPI_traffic'] for c in b['fields_tested']]
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(prior)
    result.update(passed=True,previous_checkpoint='native-motion-verification-v90.json',
        previous_goal_turn='progress',current_goal_turn='progress',new_release=False,
        goal_complete=False,ship_eligible=False,all_timing_gates_passed=False,
        ASM_foreground_and_staging_callback_executed=True,
        ASM_callback_C_differential_cases_per_compiler=11862,ASM_callback_seeded_mutations_per_compiler=4096,
        callback_rejections_per_compiler=3130,callback_fault_cases_per_compiler=300,
        callback_differential_seed=0x4699101,packet_guard_current_ELF_replays=0,
        packet_guard_prior_source_proof_current=True,comparisons=comparisons,source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v91:',len(bindings),'bindings; ASM callback/direct C fuzz/full pipeline PASS; deadline unmet; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
