#!/usr/bin/env python3
"""Bind immutable traversal and exact compact staging; keep release gates open."""
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool
from generate_native_traversal_rows import generate

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v87.json'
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

    prior=report(ROOT/'build/native-motion-verification-v86.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    assert bind(ROOT/'src/NativeFightRowsTraversalBase.inc').decode()==generate()
    for path in (Path(__file__),ROOT/'docs/native_fight_traversal.md',
                 ROOT/'tools/generate_native_traversal_rows.py',ROOT/'src/NativeFightTraversal.c',
                 ROOT/'src/NativeFightTraversal.h',ROOT/'src/NativeFightRowsTraversal.s'):
        bind(path)
    # Existing Push writes command i-1 only after row i has been read. Even
    # the earliest possible flush cannot overwrite the next unread row.
    for i in range(144):
        assert 224+9*i+9<=1520
        assert 10*i<=224+9*(i+1)
    assert 224+9*144==1520 and 152*10==1520
    for path in ('src/PunchOutNativeDirectCommands.c','src/NativeDirectCommandPush.s'):
        bind(ROOT/path)

    values={};comparisons=[]
    for cc,stack,fuzzstack,refstack,checked_flash,visit_flash,cost,sandman_c,sandman_fast,total_c,total_fast,slow_c,slow_fast in (
        ('avr',186,214,259,42644,43916,331941,445476,420325,12230500,11529704,1208956,1183805),
        ('gcc16',189,231,280,43804,44994,333810,448066,420756,12303032,11541784,1305786,1278476),
    ):
        for name,expected_flash in (('checked',checked_flash),('visit',visit_flash)):
            folder=ROOT/f'build/native-traversal-{name}-{cc}-v87'
            value=report(folder/'validation.json')
            values[cc,name]=value
            elf=folder/'rows.elf';bind(elf);binary=bind(folder/'rows.bin')
            assert len(binary)==60942
            sections={}
            for line in subprocess.check_output([tool('avr-size'),'-A',str(elf)],text=True).splitlines():
                row=line.split()
                if len(row)==3 and row[0].startswith('.'):sections[row[0]]=int(row[1])
            assert sections['.data']==2 and sections['.bss']==35 and not sections.get('.eeprom',0)
            loaded=sum(n for key,n in sections.items() if key in ('.text','.data') or key.startswith('.native_'))
            assert loaded==expected_flash
            symbols=subprocess.check_output([tool('avr-nm'),str(elf)],text=True)
            assert all(line.split()[-1] in ('__EEPROM_REGION_LENGTH__','__eeprom_end')
                       for line in symbols.splitlines() if 'eeprom' in line.lower())
            assert 'PO_NativeFightRows_ContinueBuild' in symbols
            if name=='visit':
                assert value['build_only'] and not value['runtime_verified'] and not value['ship_eligible']
                assert 'PO_NativeFightRows_Visit' in symbols and 'PO_FieldReferenceVisit' in symbols
            else:
                previous=report(ROOT/f'build/native-admitted-fight-rows-{cc}-v82/validation.json')
                assert value['rows']==value['accepted_rows']==2022 and value['rejected_rows']==0
                assert value['clipped_capture_fixtures']==6 and value['invalid_inputs']==13
                assert value['invalid_mapper_cache_cases']==6 and value['workspace_bytes']==432
                assert value['host_semantic_bytes_and_rejections_identical'] and value['ABI_and_memory_guards']
                assert value['unchanged_SPI_image_and_OAM'] and not value['runtime_integrated']
                assert value['new_static_SRAM_in_producer']==value['new_SPI_allocation_bytes']==0
                for item in value['Sandman_mapper_and_rows']:
                    assert item['row_clocks']==cost and item['begin_clocks']==40341
                def semantic_cases(v):return [{k:x for k,x in case.items() if k!='clocks'} for case in v['cases']]
                assert semantic_cases(value)==semantic_cases(previous)

        fuzz=report(ROOT/f'build/native-traversal-rows-fuzz-{cc}-v87/validation.json')
        assert fuzz['compared_rows']==1603 and fuzz['accepted_rows']==1182 and fuzz['rejected_rows']==421
        assert fuzz['warm_row_calls']==1320 and fuzz['alias_boundary_cases']==122
        assert fuzz['maximum_component_stack_bytes']==fuzzstack
        assert fuzz['ABI_and_memory_guards'] and fuzz['failure_output_unchanged']
        assert not fuzz['runtime_integrated'] and not fuzz['ship_eligible']
        values[cc,'fuzz']=fuzz

        for suite,fields,rows,expected_stack,boundaries in (
            ('fields',28,4032,stack,None),('instructions',1,144,stack,394),
            ('referee',6,864,refstack,393),
        ):
            value=report(ROOT/f'build/native-traversal-{suite}-{cc}-v87/validation.json')
            values[cc,suite]=value
            assert value['fields']==fields and value['matching_rows_per_path']==rows
            assert value['checked_and_continuation_and_host_exact']
            assert value['real_SPI_foreground_reads_and_private_staging']
            assert value['private_compact_row_bytes']==9 and value['private_stage_offset']==224
            assert value['private_stage_bytes']==1296
            assert value['new_static_SRAM_bytes']==value['new_SPI_allocation_bytes']==0
            assert value['maximum_stack_bytes']==expected_stack and value['minimum_SPI_read_gap']==17
            assert value['callback_abort_cases']==(0 if suite=='instructions' else 24)
            assert not value['runtime_integrated'] and not value['ship_eligible']
            assert not value['full_native_frontend'] and not value['field469_verified']
            assert not value['whole_bout_pacing_verified'] and not value['full_field_deadline_verified']
            if boundaries is not None:
                assert value['continuation_instruction_boundaries']==boundaries
                assert value['continuation_instruction_aborts']==2*boundaries
                assert value['continuation_interrupted_output_atomic']
            for case in value['cases']:
                a,b=case['measurements'];assert case['rows']==144 and b['visit_clocks']<a['visit_clocks']
                assert a['begin_clocks']==b['begin_clocks']
                assert a['SPI_payload_reads']==b['SPI_payload_reads']
                assert a['SPI_payload_writes']==b['SPI_payload_writes']==1296
                assert any(path.endswith('.rows') and digest==case['wire_sha256']
                           for path,digest in value['source_bindings'].items())
            for fault in value['faults']:
                assert fault['completed_private_rows']==fault['y']-80+(fault['phase']==1 and fault['event']!=3)
        fields=values[cc,'fields'];referee=values[cc,'referee']
        assert [(case['match'],case['tired']) for case in fields['cases']]==[
            (match,tired) for match in range(14) for tired in (0,1)]
        sandman=next(case for case in fields['cases'] if case['match']==11 and not case['tired'])
        a,b=sandman['measurements']
        assert (a['visit_clocks'],b['visit_clocks'])==(sandman_c,sandman_fast)
        assert b['begin_clocks']==40341 and b['SPI_payload_reads']==1394
        assert sum(c['measurements'][0]['visit_clocks'] for c in fields['cases'])==total_c
        assert sum(c['measurements'][1]['visit_clocks'] for c in fields['cases'])==total_fast
        assert max(c['measurements'][0]['visit_clocks'] for c in referee['cases'])==slow_c
        assert max(c['measurements'][1]['visit_clocks'] for c in referee['cases'])==slow_fast
        distinct={(c['match'],c['snapshot_file'],c['snapshot'],c['tired'])
                  for c in fields['cases']+referee['cases']}
        assert len(distinct)==32
        comparisons.append(dict(compiler=cc,Sandman_checked_visit_clocks=sandman_c,
            Sandman_continuation_visit_clocks=sandman_fast,Sandman_begin_clocks=40341,
            same_workload_Sandman_reduction=1-sandman_fast/sandman_c,
            roster_checked_visit_clocks=total_c,roster_continuation_visit_clocks=total_fast,
            same_workload_roster_reduction=1-total_fast/total_c,
            slowest_selected_referee_visit_clocks=slow_fast,
            selected_stack=stack,referee_stack=refstack,checked_fuzz_stack=fuzzstack,
            component_visitor_reference_test_loaded_section_bytes=visit_flash))
    for suite in ('fields','instructions','referee'):
        def results(value):return [{k:v for k,v in case.items() if k!='measurements'} for case in value['cases']]
        assert results(values['avr',suite])==results(values['gcc16',suite])
        assert values['avr',suite]['faults']==values['gcc16',suite]['faults']
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,all_selected_functional_component_tests_passed=True,
        all_component_tests_passed=False,all_timing_gates_passed=False,goal_complete=False,
        ship_eligible=False,new_release=False,previous_checkpoint='native-motion-verification-v86.json',
        previous_goal_turn='progress',current_goal_turn='progress',release_sha256=prior['release_sha256'],
        capacity=131072,minimum_free_bytes=20791,Sandman_free_bytes=30758,
        immutable_field_traversal_verified=True,private_9_byte_SPI_staging_verified=True,
        full_field_cases_per_path_per_compiler=34,distinct_display_color_pairs_per_path_per_compiler=32,
        full_field_rows_per_path_per_compiler=4896,checked_entry_rows_per_compiler=2022,
        checked_entry_fuzz_rows_per_compiler=1603,callback_aborts_per_compiler=48,
        continuation_instruction_aborts_per_compiler=1574,
        back_buffer_9_to10_stream_address_arithmetic_verified=True,
        executed_compact_row_command_consumer_verified=False,
        new_original_ROM_movement_or_raster_pixel_proof=False,
        native_foreground_table_construction_in_field_timing=False,
        full_native_frontend_integrated=False,all_performance_critical_elements_in_assembly=False,
        full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False,field469_handoff_verified=False,
        whole_bout_pacing_verified=False,whole_game_preparation_deadline_verified=False,
        whole_game_content_and_state_coverage_verified=False,full_ISR_and_upper_screen_verified=False,
        comparisons=comparisons,packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v87:',len(bindings),'bindings; traversal/staging/fuzz/abort gates PASS; timing FAILS; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
