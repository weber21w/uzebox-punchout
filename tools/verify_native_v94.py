#!/usr/bin/env python3
"""Bind persistent ASM Visit, checked-row differential fuzz and complete output."""
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool
from generate_native_row_loop import generate

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v94.json'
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
        return {k:case[k] for k in ('match','tired','snapshot_file','snapshot','warm','buffer','wide',
                                  'capacity','command_sha256','semantic_sha256','field')}
    def check_cases(value,old):
        assert list(map(identity,value['fields_tested']))==list(map(identity,old['fields_tested']))
        assert [c['SPI_traffic'] for c in value['fields_tested']]==[c['SPI_traffic'] for c in old['fields_tested']]
        for case,previous in zip(value['fields_tested'],old['fields_tested']):
            assert sum(case['instruction_profile'].values())==case['prepare_clocks']
            assert sum(case[k] for k in ('entry_clocks','foreground_clocks','begin_clocks',
                                       'stage_clocks','consume_clocks'))==case['prepare_clocks']
            assert 124440<case['prepare_clocks']<previous['prepare_clocks']
            assert case['foreground_table_writes']==(0 if case['warm'] else 683)
            assert case['instruction_profile']['PO_NativeFightRows_Visit']>0
    prior=report(ROOT/'build/native-motion-verification-v93.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    original=bind(ROOT/'src/NativeFightRowsEventsBase.inc').decode()
    assert 'r13' not in original and 'movw r12' not in original, 'shared body must preserve field-mode register'
    assert bind(ROOT/'src/NativeFightRowsLoopBase.inc').decode()==generate()
    bind(ROOT/'src/NativeFightRowsLoop.s')
    for name in ('generate_native_row_loop.py','build_native_loop_stream_avr.py',
                 'test_native_loop_rows_fuzz.py','test_native_loop_callbacks.py'):bind(ROOT/'tools'/name)
    bind(Path(__file__));bind(ROOT/'docs/native_persistent_row_loop.md')
    values={};comparisons=[]
    for cc,flash,extent,text,stack,refstack,fuzzstack,coldclocks,warmclocks in (
        ('avr',63568,65308,28858,247,273,220,1174617,526084),
        ('gcc16',63214,64908,28976,243,288,235,1138374,525900),
    ):
        folder=ROOT/f'build/native-loop-stream-{cc}-v94'
        build=report(folder/'validation.json')
        assert build['build_only'] and not build['runtime_verified'] and not build['ship_eligible']
        elf=folder/'rows.elf';bind(elf);binary=bind(folder/'rows.bin')
        assert len(binary)==extent<=65536
        oldbinary=bind(ROOT/f'build/native-event-stream-{cc}-v93/rows.bin')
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
        for name in ('PO_NativeFightEvents_Run','PO_NativeFightRows_Visit',
                     'PO_NativeFightRows_TraversalBuild','PO_NativeFightRows_ContinueBuild'):assert name in symbols,name
        for name in ('PO_NativeFightStream_Run','PO_NativeFightPlan_Stage','PO_NativeFightPlan_Consume',
                     'PO_NativeDirectCommands_PushReference','PO_NativeDirectCommands_Publish'):assert name not in symbols,name
        assert all(line.split()[-1] in ('__eeprom_end','__EEPROM_REGION_LENGTH__')
            for line in symbols.splitlines() if 'eeprom' in line.lower())
        for suite,fields,rows,expected_stack,faults in (
            ('roster',56,8064,stack,14),('referee',8,1152,refstack,14),('bus',2,288,stack,14),
            ('guards',2,288,stack,96),('packed',2,288,stack,14),('instructions',2,288,stack,16),
            ('callbacks',2,288,stack,63),
        ):
            value=report(ROOT/f'build/native-loop-{suite}-{cc}-v94/validation.json');values[cc,suite]=value
            oldsuite='bus' if suite=='callbacks' else suite
            old=report(ROOT/f'build/native-event-{oldsuite}-{cc}-v93/validation.json')
            assert value['fields']==fields and value['matching_rows']==rows
            assert value['maximum_stack_bytes']==expected_stack and len(value['transfer_faults'])==faults
            assert value['streaming_without_compact_plan'] and not value['real_staging_and_compact_consume']
            for key in ('complete_command_and_cache_SPI_equals_C_reference','same_epoch_restage_verified',
                'native_foreground_Fill_executed','native_exact_input_foreground_cache_hits',
                'complete_preparation_instruction_profile'):assert value[key],(suite,key)
            for key in ('foreground_table_supplied_by_oracle','native_frontend_integrated','field469_verified',
                'whole_bout_pacing_verified','full_preparation_deadline_verified','ship_eligible'):assert not value[key],(suite,key)
            check_cases(value,old)
        bus=values[cc,'bus']['fields_tested']
        assert [c['prepare_clocks'] for c in bus]==[coldclocks,warmclocks]
        assert [c['SPI_traffic']['transfers'] for c in bus]==[13994,4266]
        assert all(c['instruction_profile']['PO_NativeFightRows_Visit']==20059 for c in bus)
        callbacks=values[cc,'callbacks']['transfer_faults']
        tested=[c for c in callbacks if c['phase']=='callback']
        assert {(c['y'],c['callback_phase'],c['event']) for c in tested}=={
            (y,phase,event) for y in (80,81,87,88,135,136,191,223) for phase in (0,1) for event in ('reject','epoch','close')}
        assert len(tested)==48 and dict(phase='callback-wide-id',event='reject') in callbacks
        capacities=report(ROOT/f'build/native-loop-capacities-{cc}-v94/validation.json');values[cc,'capacities']=capacities
        oldcaps=report(ROOT/f'build/native-event-capacities-{cc}-v93/validation.json')
        assert capacities['capacities']==list(range(10,251,10))
        assert capacities['fields']==50 and capacities['matching_rows']==7200
        assert capacities['transfer_failures']==350 and capacities['configured_batch_tail_canaries']
        for new,old in zip(capacities['cases'],oldcaps['cases']):
            assert new['capacity']==old['capacity'] and new['maximum_stack_bytes']==stack
            check_cases(new,old)
        fuzz=report(ROOT/f'build/native-loop-rows-fuzz-{cc}-v94/validation.json');values[cc,'fuzz']=fuzz
        assert (fuzz['compared_rows'],fuzz['accepted_rows'],fuzz['rejected_rows'])==(1603,1182,421)
        assert fuzz['seed']==0x4697801 and fuzz['captured_fields']==56 and fuzz['synthetic_OAM_fields']==64
        assert fuzz['warm_row_calls']==1320 and fuzz['alias_boundary_cases']==122
        assert fuzz['maximum_row_stack_bytes']==fuzz['maximum_reference_row_stack_bytes']==fuzzstack
        assert fuzz['executed_old_and_new_checked_ASM'] and not fuzz['actual_C_and_ASM_AVR_and_kernel_SPI']
        assert fuzz['ABI_and_memory_guards'] and fuzz['unchanged_SPI_and_OAM']
        assert fuzz['failure_output_unchanged'] and fuzz['failed_output_matches_own_pre_call_bytes']
        assert not fuzz['original_ROM_movement_coverage_added']
        comparisons.append(dict(compiler=cc,loaded_section_bytes=flash,binary_extent=extent,roster_stack=stack,
            referee_stack=refstack,checked_row_fuzz_stack=fuzzstack,Sandman_cold_clocks=coldclocks,
            Sandman_warm_clocks=warmclocks,slowest_selected_referee_clocks=max(c['prepare_clocks'] for c in values[cc,'referee']['fields_tested'])))
    for suite in ('roster','referee','bus','guards','packed','instructions','callbacks'):
        a,b=values['avr',suite],values['gcc16',suite]
        assert list(map(identity,a['fields_tested']))==list(map(identity,b['fields_tested']))
        assert [c['SPI_traffic'] for c in a['fields_tested']]==[c['SPI_traffic'] for c in b['fields_tested']]
        assert a['transfer_faults']==b['transfer_faults']
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(prior)
    result.update(passed=True,previous_checkpoint='native-motion-verification-v93.json',
        previous_goal_turn='progress',current_goal_turn='progress',goal_complete=False,ship_eligible=False,new_release=False,
        all_timing_gates_passed=False,persistent_ASM_field_traversal_executed=True,
        field_frame_bytes=60,checked_public_row_frame_bytes=45,
        checked_row_differential_cases_per_compiler=1603,checked_row_alias_cases_per_compiler=122,
        additional_callback_rejection_expiry_and_wide_cases_per_compiler=49,
        total_preparations_per_compiler=124,total_rows_per_compiler=17856,
        extra_bus_guard_packed_instruction_and_callback_replay_preparations_per_compiler=10,
        preparation_failures_per_compiler=581,comparisons=comparisons,source_bindings=bindings)
    result.pop('extra_bus_guard_packed_and_instruction_replay_preparations_per_compiler',None)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v94:',len(bindings),'bindings; persistent ASM Visit/output/ABI PASS; deadline unmet; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
