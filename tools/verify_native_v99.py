#!/usr/bin/env python3
"""Bind the shared ASM catalog parser and its measured space/timing tradeoff."""
import hashlib
import json
from pathlib import Path
import subprocess
from avr_tools import tool
from pose_avr_test_cpu import load
ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v99.json'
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
        assert deltas
        return deltas
    prior=report(ROOT/'build/native-motion-verification-v98.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    for p in ('src/NativeGlyphSelect.s','tools/build_native_glyph_select_avr.py','tools/test_native_glyph_select_asm.py','docs/native_shared_glyph_selector.md'):
        bind(ROOT/p)
    bind(Path(__file__));values={};comparisons=[]
    for cc,flash,text,relocations,stack,refstack,rowstack,visitstack,unitstack,cold,warm in (
        ('avr',63256,27948,14,238,273,220,194,[85,77],1089296,440763),
        ('gcc16',63064,28226,12,234,288,235,207,[83,79],1052185,439711),
    ):
        folder=ROOT/f'build/native-glyph-select-{cc}-v99';build=report(folder/'validation.json')
        assert build['build_only'] and not build['runtime_verified'] and not build['ship_eligible']
        original=bind(ROOT/'src/PunchOutNativeGlyphExtend.c').decode()
        first=original.index('#define GLYPH_READ');last=original.index('#include "PunchOutNativeGlyphSelect.inc"')+len('#include "PunchOutNativeGlyphSelect.inc"')
        expected=original[:first]+'extern u16 PO_NativeGlyph_SelectExtensionAsm(PO_NativeGlyph*);\n#define select_extension PO_NativeGlyph_SelectExtensionAsm'+original[last:]
        assert bind(folder/'NativeGlyphAsmExtend.c').decode()==expected
        elf=folder/'rows.elf';bind(elf);binary=bind(folder/'rows.bin')
        oldfolder=ROOT/f'build/native-dispatch-stream-{cc}-v98';oldbinary=bind(oldfolder/'rows.bin')
        assert len(binary)==len(oldbinary)<=65536
        def sections(path):
            out={}
            for line in subprocess.check_output([tool('avr-size'),'-A',str(path)],text=True).splitlines():
                r=line.split()
                if len(r)==3 and r[0].startswith('.'):out[r[0]]=(int(r[1]),int(r[2]))
            return out
        sec,oldsec=sections(elf),sections(oldfolder/'rows.elf')
        assert sec['.text'][0]==text and sec['.data'][0]==2 and sec['.bss'][0]==35
        assert sum(n for name,(n,at) in sec.items() if name in ('.text','.data') or name.startswith('.native_'))==flash
        assert not sec.get('.eeprom',(0,0))[0]
        ranges=sorted((at,at+n,name) for name,(n,at) in sec.items() if name=='.text' or name.startswith('.native_'))
        assert all(a[1]<=b[0] for a,b in zip(ranges,ranges[1:])),ranges
        np,ns=load(elf);op,os=load(oldfolder/'rows.elf');relocated=0
        assert ns['PO_NativeGlyph_SelectExtensionAsm']==ns['PO_NativeGlyph_Select']+4
        for name,(n,at) in sec.items():
            if not name.startswith('.native_'):continue
            assert oldsec[name]==(n,at),name
            normalized=bytearray(binary[at:at+n])
            if name.startswith('.native_fg_'):
                for pc,instruction in np.items():
                    if not at<=pc<at+n or binary[pc:pc+instruction[2]]==oldbinary[pc:pc+instruction[2]]:continue
                    previous=op[pc]
                    assert instruction[0]==previous[0] and instruction[0] in ('call','jmp') and instruction[2]==previous[2]==4,(name,pc,instruction,previous)
                    assert any(address==instruction[3] and os.get(symbol)==previous[3]
                               for symbol,address in ns.items()),(name,pc,instruction,previous)
                    normalized[pc-at:pc-at+4]=oldbinary[pc:pc+4];relocated+=1
            assert bytes(normalized)==oldbinary[at:at+n],name
        assert relocated==relocations
        symbols=subprocess.check_output([tool('avr-nm'),str(elf)],text=True)
        assert 'PO_NativeGlyph_SelectExtensionAsm' in symbols
        assert 'select_extension' not in symbols
        assert 'PO_NativeDirectCommands_Publish' not in symbols and 'PO_NativeDirectCommands_PushReference' not in symbols
        assert all(line.split()[-1] in ('__eeprom_end','__EEPROM_REGION_LENGTH__')
            for line in symbols.splitlines() if 'eeprom' in line.lower())
        deltas={}
        for suite,fields,rows,peak,faults in (
            ('roster',56,8064,stack,14),('referee',8,1152,refstack,14),('bus',2,288,stack,14),
            ('guards',2,288,stack,96),('packed',2,288,stack,14),('instructions',2,288,stack,16),
            ('callbacks',2,288,stack,63),('reuse-faults',2,288,stack,4),('leaf-faults',2,288,stack,2),
        ):
            d=report(ROOT/f'build/native-glyph-select-{suite}-{cc}-v99/validation.json');values[cc,suite]=d
            old=report(ROOT/f'build/native-dispatch-{suite}-{cc}-v98/validation.json')
            assert d['fields']==fields and d['matching_rows']==rows and d['maximum_stack_bytes']==peak
            assert len(d['transfer_faults'])==faults and d['streaming_without_compact_plan']
            assert d['complete_command_and_cache_SPI_equals_C_reference'] and d['native_foreground_Fill_executed']
            assert not d['foreground_table_supplied_by_oracle'] and not d['ship_eligible']
            assert not d['field469_verified'] and not d['whole_bout_pacing_verified']
            if suite in ('roster','referee','bus','reuse-faults','leaf-faults'):
                assert d['exact_class_reuse_predicate_observed'] and d['no_classification_or_key_build_on_reuse']
                assert all(c['class_rows_reused']==125 for c in d['fields_tested'])
            deltas[suite]=compare(d,old)
            if cc=='avr' and suite=='referee':assert min(deltas[suite])==310 and max(deltas[suite])==321
            else:assert max(deltas[suite])<0
        assert [c['prepare_clocks'] for c in values[cc,'bus']['fields_tested']]==[cold,warm]
        assert [c['SPI_traffic']['transfers'] for c in values[cc,'bus']['fields_tested']]==[13994,4266]
        caps=report(ROOT/f'build/native-glyph-select-capacities-{cc}-v99/validation.json')
        oldcaps=report(ROOT/f'build/native-dispatch-capacities-{cc}-v98/validation.json')
        assert caps['capacities']==list(range(10,251,10)) and caps['fields']==50
        assert caps['matching_rows']==7200 and caps['transfer_failures']==350 and caps['configured_batch_tail_canaries']
        for a,b in zip(caps['cases'],oldcaps['cases']):
            assert a['capacity']==b['capacity'] and a['maximum_stack_bytes']==stack
            assert max(compare(a,b))<0
        unit=report(ROOT/f'build/native-glyph-select-unit-{cc}-v99/validation.json')
        assert (unit['cases'],unit['accepted'],unit['unknown'],unit['blank'],unit['seed'])==(11902,4017,7687,198,0x4699901)
        assert unit['cases_by_kind']=={'catalog':6804,'seeded-strips':4096,'invalid-fields':26,'mutated-catalog':512,'line-state':464}
        assert unit['real_original_C_and_integrated_ASM'] and unit['all_catalog_keys_all14images']
        assert unit['epoch_read_retries']==29 and unit['complete_glyph_scratch_status_and_SPI_trace']
        assert unit['actual_kernel_SPI'] and unit['ABI_SP_r1_and_canaries'] and unit['maximum_stack_bytes_C_ASM']==unitstack
        assert unit['result_sha256']=='d903e2156fa5eb2000b5bcf55f95ec526bbf3d7c2e50bdb5b146a31f923a42e4'
        field=report(ROOT/f'build/native-glyph-select-fields-{cc}-v99/validation.json')
        assert (field['fields'],field['accepted_fields'],field['matching_completed_rows'],field['reused_rows'])==(120,117,17106,14839)
        assert field['maximum_visit_stack_bytes']==[visitstack,visitstack]
        assert field['real_compiled_callback'] and field['callback_only_in_unused_flash'] and field['no_production_instruction_replaced']
        assert field['canonical_blank_fallback_callback'] and not field['complete_command_pipeline']
        assert field['actual_AVR_and_kernel_SPI'] and field['immutable_inputs_and_SPI'] and field['ABI_and_memory_guards']
        assert field['result_sha256']=='1050bebef1387054c80982dc8aa565c20f3acb4789583685dbc54ad0684cd1a9'
        assert not field['original_ROM_movement_coverage_added'] and not field['field469_verified'] and not field['whole_bout_pacing_verified']
        fuzz=report(ROOT/f'build/native-glyph-select-rows-fuzz-{cc}-v99/validation.json')
        assert (fuzz['compared_rows'],fuzz['accepted_rows'],fuzz['rejected_rows'])==(1603,1182,421)
        assert fuzz['alias_boundary_cases']==122 and fuzz['executed_old_and_new_checked_ASM']
        assert fuzz['maximum_row_stack_bytes']==rowstack and fuzz['failure_output_unchanged']
        comparisons.append(dict(compiler=cc,loaded_section_bytes=flash,text_bytes=text,binary_extent=len(binary),
            roster_stack=stack,referee_stack=refstack,glyph_C_reference_ASM_stack=unitstack,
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
    result.update(passed=True,previous_checkpoint='native-motion-verification-v98.json',
        previous_goal_turn='progress',current_goal_turn='progress',goal_complete=False,ship_eligible=False,new_release=False,
        shared_original_and_extension_glyph_parser_in_assembly=True,original_C_glyph_differential_cases_per_compiler=11902,
        glyph_mutated_catalog_cases_per_compiler=512,glyph_epoch_read_retries_per_compiler=29,
        unchanged_code_outside_callback_byte_verified=False,all_selected_main_cases_faster=False,
        selected_GCC7_referee_regression_clocks=[310,321],selected_referee_regression_clocks=321,
        new_static_buffers=0,new_SPI_allocation_bytes=0,
        all_timing_gates_passed=False,full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False,field469_handoff_verified=False,whole_bout_pacing_verified=False,
        comparisons=comparisons,source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('VERIFIED v99:',len(bindings),'bindings; shared ASM glyph parser PASS; mixed timing/space gain; goal ACTIVE / INCOMPLETE')

if __name__=='__main__':main()
