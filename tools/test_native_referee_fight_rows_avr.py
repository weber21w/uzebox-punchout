#!/usr/bin/env python3
"""Execute the joined referee producer, immutable ASM selector and kernel SPI."""
import json
from pathlib import Path
from test_native_collected_fight_rows_avr import variant as collected_variant,FONT,EDGE
ROOT=Path(__file__).resolve().parents[1]
REFEREE=ROOT/'build/native-referee-font-v76'


def variant(source):
    source=collected_variant(source);ref_loc=json.loads((REFEREE/'locations.json').read_text())
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("ROOT/'build/native-collected-fight-rows-host-v75'", "ROOT/'build/native-referee-fight-rows-host-v76'")
    old="    fixtures=json.loads(bind(a.host/'fixtures.json'))"
    replace(old,old+'''
    extra_host=ROOT/'build/native-referee-all-displays-host-v76'
    extra_report=json.loads(bind(extra_host/'validation.json'));assert extra_report['passed'] and extra_report['every_captured_referee_display_included']
    for path,h in extra_report['source_bindings'].items():bind(Path(path),h)
    choices={(r['class_id'],r['fine']):r for r in json.loads(bind(REFEREE/'choices.json'))}
    selected_clips={}
    for fixture in json.loads(bind(extra_host/'fixtures.json')):
        if fixture['output'] is None:continue
        key=bytes.fromhex(fixture['key']);glyph=int.from_bytes(key[2:4],'little');choice=choices.get((glyph,key[4]))
        if not choice or choice['spi']:continue
        bb=int.from_bytes(bytes.fromhex(fixture['output'])[6:8],'little');skipped=bb-choice['value']
        if 1<=skipped<=35:selected_clips.setdefault((min(skipped,3),fixture['tired']),fixture)
    assert {category for category,tired in selected_clips}=={1,2,3}
    fixtures+=list(selected_clips.values())''')
    replace("'NativeFightRowsMemoEdge.c','NativeFightEdgeLookup.s'", "'NativeFightRowsMemoReferee.c','NativeFightEdgeLookup.s','NativeRefereeGuard.c','NativeRefereeLookup.s','NativeRefereeClip.s'")
    source=source.replace('PO_NativeFightRows_MemoEdgeBuild','PO_NativeFightRows_MemoRefereeBuild')
    replace("EDGE/'font.s',EDGE/'map.s']", "EDGE/'font.s',EDGE/'map.s',REFEREE/'font.s',REFEREE/'map.s']")
    replace("('edge_' if path.parent==EDGE else '')", "('ref_' if path.parent==REFEREE else 'edge_' if path.parent==EDGE else '')")
    replace("        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)",
        f"        '-Wl,--section-start=.native_referee_font={ref_loc['font_base']:#x}',\n"
        f"        '-Wl,--section-start=.native_referee_map={ref_loc['map_base']:#x}',\n"
        f"        '-Wl,--section-start=.native_referee_bridge={ref_loc['bridge_base']:#x}',\n"
        "        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)")
    replace("'.native_edge_map'))", "'.native_edge_map','.native_referee_font','.native_referee_map','.native_referee_bridge'))")
    old="    assert flash[edge_loc['map_base']:edge_loc['map_base']+edge_loc['map_bytes']]==edge_expected[edge_loc['map_base']:edge_loc['map_base']+edge_loc['map_bytes']]"
    replace(old,old+"""
    ref_expected=bind(REFEREE/'referee.bin');ref_loc=json.loads(bind(REFEREE/'locations.json'))
    assert flash[ref_loc['font_base']:ref_loc['font_end']]==ref_expected[ref_loc['font_base']:ref_loc['font_end']]
    assert flash[ref_loc['map_base']:ref_loc['map_base']+ref_loc['map_bytes']]==ref_expected[ref_loc['map_base']:ref_loc['map_base']+ref_loc['map_bytes']]""")
    old="    assert flash[ref_loc['map_base']:ref_loc['map_base']+ref_loc['map_bytes']]==ref_expected[ref_loc['map_base']:ref_loc['map_base']+ref_loc['map_bytes']]"
    replace(old,old+"\n    assert flash[ref_loc['bridge_base']:ref_loc['bridge_end']]==ref_expected[ref_loc['bridge_base']:ref_loc['bridge_end']]")
    replace('edge_fault=None;edge_fault_seen=False', 'edge_fault=None;edge_fault_seen=False;ref_fault=None;ref_fault_seen=False;ref_context=None;clip_fault=None;clip_fault_seen=False;clip_context=None')
    replace('        nonlocal edge_fault_seen', '        nonlocal edge_fault_seen,ref_fault_seen,clip_fault_seen')
    replace('    def call(name,args):', """        if ref_fault and not ref_fault_seen and pc==symbols['PO_NativeReferee_Select']:
            ref_fault_seen=True
            if ref_fault=='epoch':put('po_epoch',(mem[symbols['po_epoch']&65535]+1)&255)
            else:put('po_native_prepare_open',0)
        if clip_fault and not clip_fault_seen and pc==symbols['PO_NativeReferee_Clip']:
            clip_fault_seen=True
            if clip_fault=='epoch':put('po_epoch',(mem[symbols['po_epoch']&65535]+1)&255)
            else:put('po_native_prepare_open',0)
    def call(name,args):""")
    old="        if len(observed)%64==0:print('PASS AVR joined rows',len(observed),flush=True)"
    replace(old,"""        if ok and ref_context is None:
            wire=bytes(mem[output:output+11]);bb=int.from_bytes(wire[6:8],'little')
            if int.from_bytes(wire[4:6],'little')==ref_loc['bridge_word'] and ref_loc['font_base']//2<=bb<ref_loc['font_end']//2:
                ref_context=(dict(c),bytes(mem),bytes(bus.image))
        if ok and clip_context is None and int.from_bytes(mem[output+4:output+6],'little') in ref_loc['bridge_words'][1:]:
            clip_context=(dict(c),bytes(mem),bytes(bus.image))
"""+old)
    replace('    edge_faults=0', """    assert ref_context is not None
    tail_mem=bytes(mem);tail_image=bytes(bus.image);ref_faults=0
    for event in ('epoch','close'):
        c,saved_mem,saved_image=ref_context;mem[:]=saved_mem;bus=CacheSPI(bytearray(saved_image),mem)
        put('po_epoch',77);put('po_native_prepare_open',1);call('PO_TableReset',{});init_reader()
        mem[output:output+11]=b'\\xa5'*11;ref_fault=event;ref_fault_seen=False
        ok,_=call('PO_NativeFightRows_MemoRefereeBuild',arguments(c))
        assert ref_fault_seen and not ok and mem[output:output+11]==b'\\xa5'*11
        assert bytes(bus.image)==saved_image
        ref_fault=None;ref_faults+=1
    mem[:]=tail_mem;bus=CacheSPI(bytearray(tail_image),mem)
    assert clip_context is not None
    clip_faults=0
    for event in ('epoch','close'):
        c,saved_mem,saved_image=clip_context;mem[:]=saved_mem;bus=CacheSPI(bytearray(saved_image),mem)
        put('po_epoch',77);put('po_native_prepare_open',1);call('PO_TableReset',{});init_reader()
        mem[output:output+11]=b'\\xa5'*11;clip_fault=event;clip_fault_seen=False
        ok,_=call('PO_NativeFightRows_MemoRefereeBuild',arguments(c))
        assert clip_fault_seen and not ok and mem[output:output+11]==b'\\xa5'*11 and bytes(bus.image)==saved_image
        clip_fault=None;clip_faults+=1
    mem[:]=tail_mem;bus=CacheSPI(bytearray(tail_image),mem)
    edge_faults=0""")
    replace('source_collection=True,','exact_referee=True,right_clip_instruction_faults=clip_faults,clipped_capture_fixtures=len(selected_clips),referee_selector_instruction_faults=ref_faults,source_collection=True,')
    # Attribute every normal Sandman sweep instruction to its linked function.
    # This measures preparation only, without inventing a whole-field budget.
    replace('    def edge_hook(pc,clock,registers,memory):', '''    profile_owners={}
    for line in subprocess.check_output([tool('avr-nm'),'-S',str(elf)],text=True).splitlines():
        columns=line.split()
        if len(columns)==4 and columns[2] in ('t','T'):
            begin,size=int(columns[0],16),int(columns[1],16)
            for pc in range(begin,begin+size,2):profile_owners[pc]=columns[3]
    # The kernel omits .size for these two routines. The last address helper
    # is exactly DEC/BRNE/RET; bind its real linked range explicitly.
    helper_end=symbols['spiram_address_wxx']+6
    assert [program[symbols['spiram_address_wxx']+n][0] for n in (0,2,4)]==['dec','brne','ret']
    for pc in range(symbols['SpiRamReadInto'],symbols['spiram_address'],2):profile_owners.setdefault(pc,'kernel_SpiRamReadInto')
    for pc in range(symbols['spiram_address'],helper_end,2):profile_owners.setdefault(pc,'kernel_SPI_address_helpers')
    profile={};profiling=False;profile_last=None;profile_calls=0
    def charge_profile(clock):
        if profile_last is not None:
            pc,previous_clock=profile_last;name=profile_owners.get(pc,'assembly_without_function_size')
            profile[name]=profile.get(name,0)+clock-previous_clock
    def edge_hook(pc,clock,registers,memory):''')
    replace('        nonlocal edge_fault_seen,ref_fault_seen,clip_fault_seen', '''        nonlocal edge_fault_seen,ref_fault_seen,clip_fault_seen,profile_last
        if profiling:charge_profile(clock);profile_last=(pc,clock)''')
    replace('        nonlocal maxstack,maximum,minimum_gap', '''        nonlocal maxstack,maximum,minimum_gap,profiling,profile_last,profile_calls
        profiling=name=='PO_NativeFightRows_MemoRefereeBuild' and c.get('match')==11 and c.get('sweep')==1
        profile_last=None''')
    old='        assert final[1]==0 and all(final[i]==saved[i] for i in (*range(2,18),28,29))'
    replace(old,'''        if profiling:charge_profile(clocks);profile_calls+=1
        profiling=False
'''+old)
    replace('    result=dict(passed=True,', '''    normal=[attempt for attempt in attempts if not attempt['tired']][0]
    assert profile_calls==144 and sum(profile.values())==normal['clocks'] and 'assembly_without_function_size' not in profile
    profile=dict(sorted(profile.items(),key=lambda item:(-item[1],item[0])))
    print('Measured Sandman row-phase instruction costs',list(profile.items())[:12],flush=True)
    result=dict(passed=True,profiled_Sandman_rows=profile_calls,Sandman_row_phase_instruction_profile=profile,''')
    replace('    for path,h in bindings.items():assert',
        "    for path in (ROOT/'tools/test_native_referee_fight_rows_avr.py',ROOT/'tools/generate_native_referee_memo.py',ROOT/'src/NativeFightRowsMemoRefereeBase.inc',ROOT/'src/NativeFightRowsReferee.c',ROOT/'src/NativeReferee.h'):bind(path)\n    for path,h in bindings.items():assert")
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
