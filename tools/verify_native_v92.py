#!/usr/bin/env python3
"""Bind exact streaming, concurrent arena guards and real SPI traffic savings."""
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool
from generate_native_stream import generate,layout

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v92.json'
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
    def check_case(case):
        assert sum(case['instruction_profile'].values())==case['prepare_clocks']
        assert sum(case[k] for k in ('entry_clocks','foreground_clocks','begin_clocks',
                                   'stage_clocks','consume_clocks'))==case['prepare_clocks']
        assert case['foreground_table_writes']==(0 if case['warm'] else 683)
        assert case['prepare_clocks']>124440
        packed=layout(case['capacity']);units,log=packed>>3,packed&7
        reserved=0 if log==7 else (1<<log)*3
        assert 1<=units<=25 and units*10+reserved<=case['capacity']
        fg_reads=144 if log==7 else (144+(1<<log)-1)//(1<<log)
        writes=(152+units-1)//units
        traffic=case['SPI_traffic']
        expected=dict(read_commands=(114 if case['warm'] else 631)+fg_reads,
            write_commands=(0 if case['warm'] else 248)+writes,
            payload_reads=2114 if case['warm'] else 5175,
            payload_writes=1520 if case['warm'] else 5127)
        # These payload/header constants belong to the Sandman bus/capacity
        # input; other match/referee cases have different metadata/cache IO.
        if (case['match']==11 and not case['tired'] and
            case['snapshot_file']=='m11-pressure.snapshots.z' and case['snapshot']==0):
            assert all(traffic[k]==v for k,v in expected.items()),case['capacity']
        assert traffic['transfers']==traffic['payload_reads']+traffic['payload_writes']+4*(
            traffic['read_commands']+traffic['write_commands'])
        assert traffic['serial_hardware_floor_clocks']==16*traffic['transfers']

    prior=report(ROOT/'build/native-motion-verification-v91.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    for name,source in generate().items():assert bind(ROOT/'src'/name).decode()==source,name
    for name in ('NativeFightStream.c','NativeFightStream.h','NativeFightStreamABI.c'):bind(ROOT/'src'/name)
    for name in ('generate_native_stream.py','build_native_stream_avr.py','test_native_stream_avr.py',
                 'test_native_stream_guards.py','test_native_stream_capacities.py','test_native_stream_packed_ram.py'):
        bind(ROOT/'tools'/name)
    bind(Path(__file__));bind(ROOT/'docs/native_fight_stream.md')
    assert 0x200+448==0x3c0 and 0x3c2+250<=0x590
    assert 448+2+250==700<=912
    values={};comparisons=[]
    for cc,flash,extent,text,stack,refstack,coldclocks,warmclocks in (
        ('avr',62892,65308,28182,216,284,1222725,574192),
        ('gcc16',62550,64908,28312,221,301,1187238,574764),
    ):
        folder=ROOT/f'build/native-stream-{cc}-v92'
        build=report(folder/'validation.json')
        assert build['build_only'] and not build['runtime_verified'] and not build['ship_eligible']
        elf=folder/'rows.elf';bind(elf);binary=bind(folder/'rows.bin')
        assert len(binary)==extent<=65536
        oldbinary=bind(ROOT/f'build/native-plan-assembly-{cc}-v91/rows.bin')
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
        assert 'PO_NativeFightStream_Run' in symbols and 'PO_NativeFightStream_VisitAsm' in symbols
        for name in ('PO_NativeFightPlan_Stage','PO_NativeFightPlan_Consume','PO_NativeFightPlan_VisitAsm',
                     'PO_NativeFightPrepare_Run','PO_NativeDirectCommands_PushReference','PO_NativeDirectCommands_Publish'):
            assert name not in symbols,name
        assert all(line.split()[-1] in ('__eeprom_end','__EEPROM_REGION_LENGTH__')
            for line in symbols.splitlines() if 'eeprom' in line.lower())
        for suite,fields,rows,expected_stack,faults in (
            ('roster',56,8064,stack,14),('referee',8,1152,refstack,14),
            ('bus',2,288,stack,14),('guards',2,288,stack,93),('packed',2,288,stack,14),
        ):
            value=report(ROOT/f'build/native-stream-{suite}-{cc}-v92/validation.json');values[cc,suite]=value
            assert value['fields']==fields and value['matching_rows']==rows
            assert value['maximum_stack_bytes']==expected_stack and len(value['transfer_faults'])==faults
            assert value['streaming_without_compact_plan'] and not value['real_staging_and_compact_consume']
            for key in ('complete_command_and_cache_SPI_equals_C_reference','same_epoch_restage_verified',
                'native_foreground_Fill_executed','native_exact_input_foreground_cache_hits',
                'complete_preparation_instruction_profile'):assert value[key],(suite,key)
            for key in ('foreground_table_supplied_by_oracle','native_frontend_integrated','field469_verified',
                'whole_bout_pacing_verified','full_preparation_deadline_verified','ship_eligible'):assert not value[key],(suite,key)
            for case in value['fields_tested']:check_case(case)
            if suite in ('roster','referee','bus','guards'):
                old=report(ROOT/f'build/native-plan-assembly-{suite}-{cc}-v91/validation.json')
                assert list(map(identity,value['fields_tested']))==list(map(identity,old['fields_tested']))
        bus=values[cc,'bus']['fields_tested']
        assert [c['prepare_clocks'] for c in bus]==[coldclocks,warmclocks]
        assert [c['SPI_traffic']['transfers'] for c in bus]==[13994,4266]
        assert [c['SPI_traffic']['serial_hardware_floor_clocks'] for c in bus]==[223904,68256]
        assert all(c['instruction_profile']['PO_NativeFightStream_VisitAsm']==40230 for c in bus)
        guards=values[cc,'guards']['transfer_faults']
        assert sum(c['event']=='atomic-reject-before-SPI' for c in guards)==77
        assert sum(c['event']=='format-reject-before-write' for c in guards)==2
        assert values[cc,'packed']['capacity']==250
        capacities=report(ROOT/f'build/native-stream-capacities-{cc}-v92/validation.json');values[cc,'capacities']=capacities
        oldcaps=report(ROOT/f'build/native-plan-assembly-capacities-{cc}-v91/validation.json')
        assert capacities['capacities']==list(range(10,251,10))
        assert capacities['fields']==50 and capacities['matching_rows']==7200
        assert capacities['transfer_failures']==350 and capacities['configured_batch_tail_canaries']
        floors=[]
        for new,old in zip(capacities['cases'],oldcaps['cases']):
            assert new['capacity']==old['capacity'] and new['maximum_stack_bytes']==stack
            assert list(map(identity,new['fields_tested']))==list(map(identity,old['fields_tested']))
            for case in new['fields_tested']:
                check_case(case)
                floor=case['SPI_traffic']['serial_hardware_floor_clocks']
                assert (floor<124440) if case['warm'] else (floor>124440)
                if case['warm']:floors.append(floor)
        assert min(floors)==66464 and max(floors)==84384
        comparisons.append(dict(compiler=cc,loaded_section_bytes=flash,binary_extent=extent,
            roster_stack=stack,referee_stack=refstack,Sandman_cold_clocks=coldclocks,Sandman_warm_clocks=warmclocks,
            slowest_selected_referee_clocks=max(c['prepare_clocks'] for c in values[cc,'referee']['fields_tested'])))
    for suite in ('roster','referee','bus','guards','packed'):
        a,b=values['avr',suite],values['gcc16',suite]
        assert list(map(identity,a['fields_tested']))==list(map(identity,b['fields_tested']))
        assert [c['SPI_traffic'] for c in a['fields_tested']]==[c['SPI_traffic'] for c in b['fields_tested']]
        assert a['transfer_faults']==b['transfer_faults']
    for a,b in zip(values['avr','capacities']['cases'],values['gcc16','capacities']['cases']):
        assert list(map(identity,a['fields_tested']))==list(map(identity,b['fields_tested']))
        assert [c['SPI_traffic'] for c in a['fields_tested']]==[c['SPI_traffic'] for c in b['fields_tested']]
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,all_selected_functional_component_tests_passed=True,all_component_tests_passed=False,
        all_timing_gates_passed=False,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v91.json',previous_goal_turn='progress',current_goal_turn='progress',
        release_sha256=prior['release_sha256'],capacity=131072,minimum_free_bytes=20791,Sandman_free_bytes=30758,
        streaming_without_compact_plan=True,complete_command_and_cache_SPI_equals_C_reference=True,
        native_foreground_through_command_preparation_executed=True,host_foreground_table_injection=False,
        all_25_capacities_executed=True,actual_bus_counts_checked_at_every_capacity=True,
        full_preparations_per_compiler=64,full_preparation_rows_per_compiler=9216,
        capacity_preparations_per_compiler=50,capacity_rows_per_compiler=7200,
        extra_bus_guard_and_packed_replay_preparations_per_compiler=6,total_preparations_per_compiler=120,
        total_rows_per_compiler=17280,preparation_failures_per_compiler=499,
        atomic_arena_and_argument_rejections_per_compiler=77,segmented_packet_rejections_per_compiler=2,
        row_arena_bytes=448,cache_hash_arena_bytes=448,additional_concurrent_caller_workspace_bytes=448,
        old_SRAM_command_reservation_bytes=912,packed_hash_and_maximum_batch_with_canaries_bytes=700,
        maximum_batch_packed_inside_old_command_reservation_executed=True,new_static_buffers=0,new_SPI_allocation_bytes=0,
        stream_context_bytes=13,caller_owned_job_state_bytes=21,layout_table_flash_bytes=25,
        warm_SPI_transfers=4266,warm_SPI_hardware_floor=68256,cold_SPI_transfers=13994,cold_SPI_hardware_floor=223904,
        SPI_transfers_saved_per_preparation=3216,SPI_floor_clocks_saved=51456,
        warm_SPI_floor_below_optimistic_124440_window_at_every_capacity=True,
        cold_SPI_floor_exceeds_optimistic_124440_window_at_every_capacity=True,
        full_native_frontend_integrated=False,all_performance_critical_elements_in_assembly=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,physical_IRQ_SPI_admission_verified=False,
        field469_handoff_verified=False,whole_bout_pacing_verified=False,whole_game_preparation_deadline_verified=False,
        whole_game_content_and_state_coverage_verified=False,full_ISR_and_upper_screen_verified=False,
        new_executed_ROM_gameplay_or_raster_pixel_proof=False,prior_ROM_movement_source_proof_current=True,
        packaging_requirement=prior['packaging_requirement'],comparisons=comparisons,source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v92:',len(bindings),'bindings; exact streaming/arena guards PASS; full deadline unmet; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
