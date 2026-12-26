#!/usr/bin/env python3
"""Bind resident-ID staging and the executed compact-row command consumer."""
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v88.json'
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
    prior=report(ROOT/'build/native-motion-verification-v87.json')
    assert not prior['ship_eligible'] and not prior['goal_complete']
    for path in (Path(__file__),ROOT/'docs/native_fight_plan.md',ROOT/'src/NativeFightPlan.c',ROOT/'src/NativeFightPlan.h',
                 ROOT/'tools/build_native_fight_plan_avr.py',ROOT/'tools/test_native_fight_plan_avr.py',
                 ROOT/'tools/test_native_fight_plan_batch_bounds.py',ROOT/'tools/test_native_fight_plan_capacities.py'):
        bind(path)
    values={};comparisons=[]
    for cc,flash,reference_size,stack,refstack,stage,consume,warmstage,warmconsume,worst in (
        ('avr',56436,578,187,264,469167,711337,469186,205095,1837064),
        ('gcc16',56566,504,192,280,449553,668088,449572,197720,1873986),
    ):
        folder=ROOT/f'build/native-fight-plan-{cc}-v88'
        built=report(folder/'validation.json')
        assert built['build_only'] and not built['runtime_verified'] and not built['ship_eligible']
        elf=folder/'rows.elf';bind(elf);binary=bind(folder/'rows.bin');assert len(binary)==60942
        old=bind(ROOT/f'build/native-traversal-visit-{cc}-v87/rows.bin')
        sections={}
        for line in subprocess.check_output([tool('avr-size'),'-A',str(elf)],text=True).splitlines():
            row=line.split()
            if len(row)==3 and row[0].startswith('.'):sections[row[0]]=(int(row[1]),int(row[2]))
        assert sum(n for name,(n,at) in sections.items() if name in ('.text','.data') or name.startswith('.native_'))==flash
        assert sections['.data'][0]==2 and sections['.bss'][0]==35 and not sections.get('.eeprom',(0,0))[0]
        assert sections['.native_plan_reference']==(reference_size,0xb980)
        for name,(n,at) in sections.items():
            if name.startswith('.native_') and name!='.native_plan_reference':assert binary[at:at+n]==old[at:at+n],name
        symbols=subprocess.check_output([tool('avr-nm'),str(elf)],text=True)
        for name in ('PO_NativeFightPlan_Init','PO_NativeFightPlan_Stage','PO_NativeFightPlan_Consume',
                     'PO_NativeDirectCommands_Push','PO_NativeDirectCommands_PushReference'):
            assert any(line.split()[-1]==name for line in symbols.splitlines()),name
        assert 'PO_NativeDirectCommands_Publish' not in symbols and 'PO_NativeSourcePair_IsCurrent' not in symbols
        assert all(line.split()[-1] in ('__eeprom_end','__EEPROM_REGION_LENGTH__')
                   for line in symbols.splitlines() if 'eeprom' in line.lower())
        for suite,fields,rows,expected_stack in (('roster',56,8064,stack),('referee',8,1152,refstack)):
            value=report(ROOT/f'build/native-fight-plan-{suite}-{cc}-v88/validation.json');values[cc,suite]=value
            assert value['fields']==fields and value['matching_rows']==rows and value['capacity']==90
            assert value['maximum_stack_bytes']==expected_stack and len(value['transfer_faults'])==14
            assert value['complete_command_and_cache_SPI_equals_C_reference']
            assert value['real_staging_and_compact_consume'] and value['same_epoch_restage_verified']
            assert value['foreground_table_supplied_by_oracle'] and not value['native_frontend_integrated']
            assert not value['field469_verified'] and not value['whole_bout_pacing_verified']
            assert not value['full_preparation_deadline_verified'] and not value['ship_eligible']
            assert sum(not c['warm'] for c in value['fields_tested'])==fields//2
            for case in value['fields_tested']:
                for key,suffix in (('command_sha256','.commands'),('semantic_sha256','.rows')):
                    assert any(path.endswith(suffix) and digest==case[key] for path,digest in value['source_bindings'].items())
        roster=values[cc,'roster'];referee=values[cc,'referee']
        assert {c['match'] for c in roster['fields_tested']}==set(range(14))
        assert {c['tired'] for c in roster['fields_tested']}=={0,1}
        selected=[c for c in roster['fields_tested'] if c['match']==11 and not c['tired']]
        assert len(selected)==2
        cold,warm=selected
        assert not cold['warm'] and warm['warm']
        assert (cold['stage_clocks'],cold['consume_clocks'])==(stage,consume)
        assert (warm['stage_clocks'],warm['consume_clocks'])==(warmstage,warmconsume)
        assert cold['begin_clocks']==warm['begin_clocks']==40341
        assert max(c['begin_clocks']+c['stage_clocks']+c['consume_clocks'] for c in referee['fields_tested'])==worst
        capacities=report(ROOT/f'build/native-fight-plan-capacities-{cc}-v88/validation.json');values[cc,'capacities']=capacities
        assert capacities['capacities']==list(range(10,251,10)) and capacities['configured_batch_tail_canaries']
        assert capacities['fields']==50 and capacities['matching_rows']==7200
        assert capacities['transfer_namespace_and_init_faults']==350
        assert [c['capacity'] for c in capacities['cases']]==list(range(10,251,10))
        for case in capacities['cases']:
            assert case['fields']==2 and case['maximum_stack_bytes']==stack
            assert [c['command_sha256'] for c in case['fields_tested']]==[cold['command_sha256'],warm['command_sha256']]
        # Bind/check each child's guards, namespace rejection and equality flag,
        # rather than trusting only the capacity runner's aggregate counts.
        for capacity in range(10,251,10):
            child=report(ROOT/f'build/native-fight-plan-capacities-{cc}-v88/capacity-{capacity:03}/validation.json')
            assert child['capacity']==capacity and child['same_epoch_restage_verified']
            assert child['complete_command_and_cache_SPI_equals_C_reference'] and len(child['transfer_faults'])==14
        comparisons.append(dict(compiler=cc,component_loaded_section_bytes=flash,reference_test_function_bytes=reference_size,
            roster_stack=stack,referee_stack=refstack,Sandman_begin_clocks=40341,
            Sandman_cold_stage_clocks=stage,Sandman_cold_consume_clocks=consume,
            Sandman_cold_total_clocks=40341+stage+consume,
            Sandman_warm_stage_clocks=warmstage,Sandman_warm_consume_clocks=warmconsume,
            Sandman_warm_total_clocks=40341+warmstage+warmconsume,slowest_selected_referee_total_clocks=worst))
    def semantic(value):
        return [{k:v for k,v in case.items() if not k.endswith('_clocks')} for case in value['fields_tested']]
    for suite in ('roster','referee'):
        assert semantic(values['avr',suite])==semantic(values['gcc16',suite])
        assert values['avr',suite]['transfer_faults']==values['gcc16',suite]['transfer_faults']
    for a,b in zip(values['avr','capacities']['cases'],values['gcc16','capacities']['cases']):
        assert a['capacity']==b['capacity'] and semantic(a)==semantic(b)
    oldwire=bind(ROOT/'build/native-traversal-fields-avr-v87/m11-t0.rows')
    newwire=bind(ROOT/'build/native-fight-plan-roster-avr-v88/c22.rows')
    assert int.from_bytes(oldwire[117:119],'little')==1809
    assert int.from_bytes(newwire[117:119],'little')==810
    assert oldwire!=newwire
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,all_selected_functional_component_tests_passed=True,
        all_component_tests_passed=False,all_timing_gates_passed=False,goal_complete=False,ship_eligible=False,new_release=False,
        previous_checkpoint='native-motion-verification-v87.json',previous_goal_turn='progress',current_goal_turn='progress',
        release_sha256=prior['release_sha256'],capacity=131072,minimum_free_bytes=20791,Sandman_free_bytes=30758,
        production_compact_plan_and_command_consumer_executed=True,
        resident_foreground_source_ID_namespace_verified=True,v87_foreground_staging_fixture_namespace_superseded=True,
        entire_command_and_source_cache_SPI_equals_direct_C_reference=True,same_epoch_row_cache_lifetime_verified=True,
        batch_capacities_executed=list(range(10,251,10)),field_executions_per_compiler=114,row_plans_per_compiler=16416,
        transfer_namespace_and_initialization_failures_per_compiler=378,new_static_buffers=0,new_SPI_allocation_bytes=0,
        caller_owned_plan_state_bytes=13,
        native_foreground_Fill_integration_verified=False,new_executed_ROM_movement_or_full_raster_pixel_proof=False,
        full_native_frontend_integrated=False,all_performance_critical_elements_in_assembly=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,physical_IRQ_SPI_admission_verified=False,
        field469_handoff_verified=False,whole_bout_pacing_verified=False,whole_game_preparation_deadline_verified=False,
        whole_game_content_and_state_coverage_verified=False,full_ISR_and_upper_screen_verified=False,
        comparisons=comparisons,packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v88:',len(bindings),'bindings; resident-ID staging/command/cache/guard gates PASS; timing FAILS; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
