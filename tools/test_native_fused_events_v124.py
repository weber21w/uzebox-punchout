#!/usr/bin/env python3
"""Verify fused events, all240 latches, keys, cache guards and caller ABI."""
from pathlib import Path
from test_native_field_bitplanes import variant as previous

ROOT = Path(__file__).resolve().parents[1]


def events(oam, height):
    result = bytearray(18)
    result[0] = 1
    for sprite in range(3, 64):
        if not 8 < oam[sprite * 4 + 3] < 240:
            continue
        top = oam[sprite * 4] + 1
        if top >= 224:
            continue
        for y in (top, top + 8, *([top + 16] if height == 16 else [])):
            if 80 <= y < 224:
                result[(y - 80) >> 3] |= 1 << ((y - 80) & 7)
    return bytes(result)


def variant(source):
    source = previous(source)

    def change(old, new):
        nonlocal source
        assert source.count(old) == 1, (old, source.count(old))
        source = source.replace(old, new)

    old = "source=ROOT/'src/NativeFieldBitplanes.s'"
    change(old, '''from generate_native_fused_events_v124 import mapper
    original=ROOT/'src/NativeFieldBitplanes.inc';bind(original)
    inc=out/'NativeFieldFusedEvents.inc';inc.write_text(mapper(original.read_text()));bind(inc)
    source=out/'NativeFieldFusedEvents.s';source.write_text('#include "NativeFieldFusedEvents.inc"\\n');bind(source)
    foreground=out/'FusedForeground.s';original_fg=ROOT/'src/NativeFieldForeground.s';bind(original_fg)
    text=original_fg.read_text();assert text.count(' ori r25,192')==1
    foreground.write_text(text.replace(' ori r25,192',' ori r25,224'));bind(foreground)''')
    change("str(ROOT/'src/NativeFieldForeground.s'),'-x','none'", "str(foreground),str(ROOT/'src/NativeFieldEventsCopy.s'),'-x','none'")
    change("'-Wl,-e,PO_NativeFieldBatch_Begin,-u,PO_NativeFieldForeground'", "'-Wl,-e,PO_NativeFieldBatch_Begin,-u,PO_NativeFieldForeground,-u,PO_NativeFieldEvents_Copy'")
    change('fg_calls=fg_max=fg_compared=group_compared=0', 'fg_calls=fg_max=fg_compared=group_compared=0;event_copies=event_copy_max=0')
    change('query_calls,fg_calls,fg_max', 'query_calls,fg_calls,fg_max,event_copies,event_copy_max')
    old = "        if name=='PO_NativeFieldForeground':allowed|=set(range(fg_output,fg_output+307))"
    change(old, old + "\n        if name=='PO_NativeFieldEvents_Copy':allowed|=set(range(work,work+18))")
    old = "        elif name.endswith('Begin'):begin_calls+=1;begin_max=max(begin_max,clocks)"
    change(old, "        elif name=='PO_NativeFieldEvents_Copy':event_copies+=1;event_copy_max=max(event_copy_max,clocks)\n" + old)
    change('bytes((height|192,77,oam_at&255,oam_at>>8))', 'bytes((height|224,77,oam_at&255,oam_at>>8))')
    old = "        assert mem[work+120:work+240]==b'\\xa5'*120"
    change(old, '''        assert mem[work+120:work+138]==fused_events(oam,height),(index,label,'fused events')
        assert mem[work+138:work+240]==b'\\xa5'*102
        mem[fg_source:fg_source+8]=struct.pack('<H6B',oam_at,80,height,0,0,0,176)
        untouched=bytes(mem[work+18:work+448])
        assert call('PO_NativeFieldEvents_Copy',{24:fg_source&255,25:fg_source>>8,22:work&255,23:work>>8})[0]
        assert mem[work:work+18]==fused_events(oam,height) and mem[work+18:work+448]==untouched''')
    old = '    for path,h in bindings.items():assert'
    change(old, '''    event_copy_invalid=0
    for kind,offset,value in (('header',428,16|192),('header',428,16|128),('header',429,78),('header',430,(oam_at+1)&255),
        ('source',0,0),('source',3,9),('arg',24,0),('arg',22,0),('arg',22,65535),('global',0,0),('global',1,78)):
        mem[:]=context;mem[fg_source:fg_source+8]=base;mem[work:work+18]=b'\\xa5'*18
        arguments={24:fg_source&255,25:fg_source>>8,22:work&255,23:work>>8}
        if kind=='header':mem[work+offset]=value
        elif kind=='source':
            if offset==0:mem[fg_source:fg_source+2]=b'\\0\\0'
            else:mem[fg_source+offset]=value
        elif kind=='arg':arguments[offset]=value&255;arguments[offset+1]=value>>8
        else:put('po_epoch' if offset else 'po_native_prepare_open',value)
        assert not call('PO_NativeFieldEvents_Copy',arguments)[0] and mem[work:work+18]==b'\\xa5'*18
        event_copy_invalid+=1
    for path in (ROOT/'tools/test_native_fused_events_v124.py',ROOT/'tools/generate_native_fused_events_v124.py',ROOT/'src/NativeFieldEventsCopy.s'):bind(path)
''' + old)
    change('        fields=len(fields),', '        fields=len(fields),fused_event_fields=len(fields),event_copies=event_copies,event_copy_invalid=event_copy_invalid,maximum_event_copy_clocks=event_copy_max,cache_version=224,')
    return source


if __name__ == '__main__':
    base = ROOT / 'tools/test_native_mapper_batch.py'
    exec(compile(variant(base.read_text()), str(base), 'exec'),
         dict(__name__='__main__', __file__=str(base), fused_events=events))
