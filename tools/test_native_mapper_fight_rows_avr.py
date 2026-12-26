#!/usr/bin/env python3
"""Execute per-field ASM mapper preparation in the real joined producer.

Compare to unchanged v76 host/PPU fixtures; include Begin in field cost so the
speed result cannot hide precomputation. Keep IRQ/failure and clipped cases.
"""
from pathlib import Path
from test_native_referee_fight_rows_avr import variant as referee_variant,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=referee_variant(source)
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("'NativeFightRowsMemoReferee.c'", "'NativeFightRowsMemoMapper.c','NativeMapperBatch.s'")
    source=source.replace('PO_NativeFightRows_MemoRefereeBuild','PO_NativeFightRows_MemoMapperBuild')
    replace('cache=work+400;', 'cache=work+432;')
    replace('-u,PO_NativeFightRows_MemoBegin', '-u,PO_NativeMapperBatch_Begin')
    old="        assert call('PO_NativeFightRows_MemoBegin',{24:work&255,25:work>>8,22:448&255,23:448>>8})[0]"
    replace(old,"""        begin_reads=len(bus.reads)
        ok,begin_clocks=call('PO_NativeMapperBatch_Begin',{24:work&255,25:work>>8,22:448&255,23:448>>8,
            20:oam_at&255,21:oam_at>>8,18:c['height'],16:c['top'],14:c['bottom']})
        assert ok
        if recording_begin:begins.append(dict(match=c['match'],profile=c['profile'],snapshot=c['snapshot'],sweep=c.get('sweep',0),
            clocks=begin_clocks,SPI_payload_bytes=len(bus.reads)-begin_reads))""")
    replace('    for c in execution_fixtures:', '    begins=[];recording_begin=True\n    for c in execution_fixtures:')
    replace('    assert ref_context is not None', '    recording_begin=False\n    assert ref_context is not None')
    replace('    normal=[attempt for attempt in attempts if not attempt[\'tired\']][0]', '''    field_totals=[]
    for attempt in attempts:
        start=[b for b in begins if b['match']==11 and b['profile']=='pressure' and b['sweep']==attempt['tired']+1]
        assert len(start)==1
        field_totals.append(dict(tired=attempt['tired'],begin_clocks=start[0]['clocks'],row_clocks=attempt['clocks'],
            clocks=start[0]['clocks']+attempt['clocks'],SPI_payload_bytes=start[0]['SPI_payload_bytes']+attempt['SPI_payload_bytes'],
            complete_field_prepared=False))
    normal=[attempt for attempt in attempts if not attempt['tired']][0]''')
    replace('exact_referee=True,','per_field_ASM_mapper=True,mapper_Begin_included_in_timing=True,Sandman_mapper_and_rows=field_totals,mapper_begin_calls=begins,exact_referee=True,')
    replace('workspace_bytes=368,','workspace_bytes=432,')
    replace('    def call(name,args):','    row_max=0;mapper_fault=None;mapper_fault_seen=False\n    def call(name,args):')
    replace('        nonlocal maxstack,maximum,minimum_gap,profiling,profile_last,profile_calls',
        '        nonlocal maxstack,maximum,minimum_gap,profiling,profile_last,profile_calls,row_max')
    replace('        return final[24],clocks',"        if name=='PO_NativeFightRows_MemoMapperBuild':row_max=max(row_max,clocks)\n        return final[24],clocks")
    replace('maximum_row_call_clocks=maximum,','maximum_row_call_clocks=row_max,maximum_component_call_clocks=maximum,')
    replace('        nonlocal edge_fault_seen,ref_fault_seen,clip_fault_seen,profile_last', '''        nonlocal edge_fault_seen,ref_fault_seen,clip_fault_seen,profile_last,mapper_fault_seen
        if mapper_fault and not mapper_fault_seen and pc==symbols['PO_NativeMapperBatch_LineHigh']:
            mapper_fault_seen=True
            if mapper_fault=='epoch':put('po_epoch',(mem[symbols['po_epoch']&65535]+1)&255)
            else:put('po_native_prepare_open',0)''')
    replace('    # Invalid input and closed entry never write', '''    mapper_faults=0
    for event in ('epoch','close'):
        put('po_epoch',77);put('po_native_prepare_open',1);call('PO_TableReset',{});init_reader()
        c=execution_fixtures[-1];mem[source:source+8]=struct.pack('<H6B',oam_at,c['y'],c['height'],c['low_fe'],c['high_fe'],c['match'],c['bottom'])
        mem[output:output+11]=b'\\xa5'*11;mapper_fault=event;mapper_fault_seen=False
        ok,_=call('PO_NativeFightRows_MemoMapperBuild',arguments(c))
        assert mapper_fault_seen and not ok and mem[output:output+11]==b'\\xa5'*11
        mapper_fault=None;mapper_faults+=1
    # Invalid input and closed entry never write''')
    replace('    for path in (Path(__file__),ROOT/\'tools/pose_avr_test_cpu.py\'', '''    # A cache from a different OAM pointer, geometry, viewport or memory
    # layout cannot be silently reused, even with the same epoch.
    put('po_epoch',77);put('po_native_prepare_open',1);call('PO_TableReset',{});init_reader()
    cached_source=bytes(mem[source:source+8]);cached_state=bytes(mem[state:state+28]);cached_oam=bytes(mem[oam_at:oam_at+256]);cache_invalid=0
    for change in ('height','top','bottom','pointer','capacity','reader_overlap'):
        mem[source:source+8]=struct.pack('<H6B',oam_at,c['y'],c['height'],c['low_fe'],c['high_fe'],c['match'],c['bottom']);mem[state:state+28]=cached_state
        args=arguments(c)
        if change=='height':mem[source+3]=8 if c['height']==16 else 16
        elif change=='top':args[20]=(c['top']+1)&255
        elif change=='bottom':mem[source+7]=(c['bottom']+1)&255
        elif change=='pointer':mem[0x800:0x900]=cached_oam;mem[source:source+2]=(0x800).to_bytes(2,'little')
        elif change=='capacity':args[10]=431&255;args[11]=431>>8
        else:mem[state:state+2]=(work+400).to_bytes(2,'little')
        mem[output:output+11]=b'\\xa5'*11
        assert not call('PO_NativeFightRows_MemoMapperBuild',args)[0] and mem[output:output+11]==b'\\xa5'*11,change
        cache_invalid+=1
    mem[source:source+8]=cached_source;mem[state:state+28]=cached_state
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py\'''')
    replace('per_field_ASM_mapper=True,','per_field_ASM_mapper=True,mapper_instruction_faults=mapper_faults,invalid_mapper_cache_cases=cache_invalid,')
    replace('    for path,h in bindings.items():assert',
        "    for path in (ROOT/'tools/test_native_mapper_fight_rows_avr.py',ROOT/'tools/generate_native_mapper_rows.py',ROOT/'src/NativeMapperBatch.h',ROOT/'src/NativeFightRowsMapper.c',ROOT/'src/NativeFightRowsMapperBase.inc',ROOT/'src/NativeFightRowsMemoMapperBase.inc'):bind(path)\n    for path,h in bindings.items():assert")
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
