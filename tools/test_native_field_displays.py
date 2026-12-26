#!/usr/bin/env python3
"""Compare all selected PPU maps and actual61-sprite foreground bytes."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    source=source.replace('PO_NativeMapperBatch_','PO_NativeFieldBatch_')
    replace('from test_native_display_glyphs import fetch_trace',
        'from test_native_display_glyphs import fetch_trace\nfrom native_row_inputs import foreground_key\nfrom test_native_mapper_batch import viewport\nimport struct')
    replace('    maximum_stack=begin_max=query_max=fields=compared=queried=0;',
        '    fg_source=0x680;fg_output=work+34;fg_compared=fg_max=0\n    maximum_stack=begin_max=query_max=fields=compared=queried=0;')
    replace('        nonlocal maximum_stack,begin_max,query_max','        nonlocal maximum_stack,begin_max,query_max,fg_max')
    replace('        assert set(writes)<=allowed,(name,set(writes)-allowed)',
        "        if name=='PO_NativeFieldForeground':allowed|=set(range(fg_output,fg_output+307))\n        assert set(writes)<=allowed,(name,set(writes)-allowed)")
    replace('        return final[24],clocks', "        if name=='PO_NativeFieldForeground':fg_max=max(fg_max,clocks)\n        return (final[24]|final[25]<<8 if name=='PO_NativeFieldForeground' else final[24]),clocks")
    replace("                assert got==trace[y][0];queried+=1", """                assert got==trace[y][0];queried+=1
                scroll=viewport(oam,y,m['top_scroll'],m['bottom_scroll'])
                mem[fg_source:fg_source+8]=struct.pack('<H6B',oam_at,y,height,m['low_fe'],m['high_fe'],c['match'],scroll)
                mem[fg_output:fg_output+307]=b'\\xa5'*307
                immutable=bytes(mem[work+341:work+448]);old_oam=bytes(mem[oam_at:oam_at+256])
                length,_=call('PO_NativeFieldForeground',{24:fg_source&255,25:fg_source>>8,22:fg_output&255,23:fg_output>>8,
                    20:307&255,21:307>>8,18:work&255,19:work>>8})
                want=bytes((c['match'],scroll))+foreground_key(oam,height,m['low_fe'],m['high_fe'],y)
                assert length==len(want) and mem[fg_output:fg_output+307]==want+b'\\xa5'*(307-len(want))
                assert mem[work+341:work+448]==immutable and mem[oam_at:oam_at+256]==old_oam
                fg_compared+=1""")
    replace('all_captured_referee_displays_included=True,',
        'foreground_row_comparisons=fg_compared,maximum_foreground_clocks=fg_max,all_captured_referee_displays_included=True,')
    replace('    for path,h in bindings.items():assert',
        "    for path in (ROOT/'tools/test_native_field_displays.py',ROOT/'tools/native_row_inputs.py',ROOT/'tools/test_native_mapper_batch.py'):bind(path)\n    for path,h in bindings.items():assert")
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_mapper_batch_displays.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
