#!/usr/bin/env python3
"""Execute the edge producer with ASM memo/key paths and actual kernel SPI."""
import json
from pathlib import Path
from test_native_memo_fight_rows_avr import variant as memo_variant,FONT
ROOT=Path(__file__).resolve().parents[1]
EDGE=ROOT/'build/native-fight-edge-font-v74'


def variant(source):
    source=memo_variant(source);loc=json.loads((EDGE/'locations.json').read_text())
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("ROOT/'build/native-physical-fight-rows-host-v73'", "ROOT/'build/native-edge-fight-rows-host-v74'")
    replace("'NativeFightRowsMemo.c'", "'NativeFightRowsMemoEdge.c','NativeFightEdgeLookup.s'")
    replace("'PunchOutNativeRow.c'", "'NativeRowForegroundSupport.c','NativeRowForeground.s'")
    source=source.replace('PO_NativeFightRows_MemoBuild','PO_NativeFightRows_MemoEdgeBuild')
    replace("sources += [ROOT/'kernel/spiram.s',shim,FONT/'font.s',FONT/'map.s']",
        "sources += [ROOT/'kernel/spiram.s',shim,FONT/'font.s',FONT/'map.s',EDGE/'font.s',EDGE/'map.s']")
    replace("obj=out/(path.stem+'.o')", "obj=out/(('edge_' if path.parent==EDGE else '')+path.stem+'.o')")
    replace("        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)",
        f"        '-Wl,--section-start=.native_edge_font={loc['font_base']:#x}',\n"
        f"        '-Wl,--section-start=.native_edge_map={loc['map_base']:#x}',\n"
        "        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)")
    replace("'.native_solo_bridge'))", "'.native_solo_bridge','.native_edge_font','.native_edge_map'))")
    old="    assert flash[loc['map_base']:loc['map_base']+loc['map_bytes']]==expected[loc['map_base']:loc['map_base']+loc['map_bytes']]"
    replace(old,old+"""
    edge_expected=bind(EDGE/'edge.bin');edge_loc=json.loads(bind(EDGE/'locations.json'))
    assert flash[edge_loc['font_base']:edge_loc['font_end']]==edge_expected[edge_loc['font_base']:edge_loc['font_end']]
    assert flash[edge_loc['map_base']:edge_loc['map_base']+edge_loc['map_bytes']]==edge_expected[edge_loc['map_base']:edge_loc['map_base']+edge_loc['map_bytes']]""")
    replace('maxstack=maximum=accepted=rejected=0;fault=None;fault_seen=False;minimum_gap=999999',
        'maxstack=maximum=accepted=rejected=0;fault=None;fault_seen=False;minimum_gap=999999;edge_fault=None;edge_fault_seen=False')
    replace('    def call(name,args):',"""    def edge_hook(pc,clock,registers,memory):
        nonlocal edge_fault_seen
        if edge_fault and not edge_fault_seen and pc==symbols['PO_NativeFightEdge_Select']:
            edge_fault_seen=True
            if edge_fault=='epoch':put('po_epoch',(mem[symbols['po_epoch']&65535]+1)&255)
            else:put('po_native_prepare_open',0)
    def call(name,args):""")
    replace('hardware_stack=True,io_read=read,io_write=bus.write,max_steps=2000000)',
        'hardware_stack=True,io_read=read,io_write=bus.write,max_steps=2000000,instruction_hook=edge_hook)')
    replace('    # Transfer faults are detected',"""    edge_faults=0
    for event in ('epoch','close'):
        put('po_epoch',77);put('po_native_prepare_open',1);call('PO_TableReset',{});init_reader()
        c=dict(execution_fixtures[-1],y=80);mem[source:source+8]=struct.pack('<H6B',oam_at,80,c['height'],c['low_fe'],c['high_fe'],c['match'],c['bottom'])
        mem[output:output+11]=b'\\xa5'*11;edge_fault=event;edge_fault_seen=False
        ok,_=call('PO_NativeFightRows_MemoEdgeBuild',arguments(c))
        assert edge_fault_seen and not ok and mem[output:output+11]==b'\\xa5'*11
        edge_fault=None;edge_faults+=1
    # Transfer faults are detected""")
    replace('assembly_band_memo=True,','fixed_background_edge=True,assembly_ordered_foreground_key=True,edge_instruction_faults=edge_faults,assembly_band_memo=True,')
    replace('    for path,h in bindings.items():assert',
        "    for path in (ROOT/'tools/test_native_edge_fight_rows_avr.py',ROOT/'src/NativeFightRowsMemo.c',ROOT/'src/NativeFightRowsMemoEdgeBase.inc',ROOT/'tools/generate_native_edge_memo.py',ROOT/'src/NativeFightRowsEdge.c',ROOT/'src/PunchOutNativeRow.c',ROOT/'src/NativeFightEdge.h'):bind(path)\n    for path,h in bindings.items():assert")
    return source


def main():
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE))


if __name__=='__main__':main()
