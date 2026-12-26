#!/usr/bin/env python3
"""Verify mapper/group preparation and exact all61 foreground keys on AVR."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    source=source.replace('PO_NativeMapperBatch_','PO_NativeFieldBatch_')
    source=source.replace("source=ROOT/'src/NativeMapperBatch.s'", "source=ROOT/'src/NativeFieldBatch.s'")
    replace('from test_native_mapper import reference', 'from test_native_mapper import reference\nfrom native_row_inputs import foreground_key')
    replace("'-Wl,-e,PO_NativeFieldBatch_Begin',str(source),str(shim),", "'-Wl,-e,PO_NativeFieldBatch_Begin,-u,PO_NativeFieldForeground','-x','assembler-with-cpp',str(source),str(ROOT/'src/NativeMapperBatch.s'),str(ROOT/'src/NativeFieldForeground.s'),'-x','none',str(shim),")
    replace('    active_fault=None;fault_seen=False', '    fg_source=0x500;fg_output=0xb00;fg_calls=fg_max=fg_compared=group_compared=0\n    active_fault=None;fault_seen=False')
    replace('        nonlocal maximum_stack,begin_max,query_max,begin_calls,query_calls',
        '        nonlocal maximum_stack,begin_max,query_max,begin_calls,query_calls,fg_calls,fg_max')
    replace('        assert set(writes)<=allowed,(name,set(writes)-allowed)',
        "        if name=='PO_NativeFieldForeground':allowed|=set(range(fg_output,fg_output+307))\n        assert set(writes)<=allowed,(name,set(writes)-allowed)")
    replace("        if name.endswith('Begin'):begin_calls+=1;begin_max=max(begin_max,clocks)",
        "        if name=='PO_NativeFieldForeground':fg_calls+=1;fg_max=max(fg_max,clocks)\n        elif name.endswith('Begin'):begin_calls+=1;begin_max=max(begin_max,clocks)")
    replace('        return final[24],clocks', "        return (final[24]|final[25]<<8 if name=='PO_NativeFieldForeground' else final[24]),clocks")
    replace("    if a.smoke:fields=fields[:3]+fields[captured:captured+3]+fields[-4:]", '''    # Every sprite Y byte and both heights, rotating exact group edges and
    # first3 non-port sprites. Full61 cases explicitly exceed the mapper's8.
    for y0 in range(256):
        for height in (8,16):
            oam=bytearray((255,0,0,0))*64
            for i,x in zip((0,1,2,3,7,8,15,16,63),(9,239,9,8,9,239,240,239,9)):
                oam[4*i:4*i+4]=bytes((y0,(i*37+y0)&255,128 if i&1 else 0,x))
            fields.append((bytes(oam),height,176,139,2,'band-edges'))
    for y in (80,87,88,135,191,223):
        for height in (8,16):
            oam=bytes(value for i in range(64) for value in (y-1,(i*31)&255,(i*37)&255,9+(i*11)%231))
            fields.append((oam,height,176,139,2,'full61'))
    if a.smoke:fields=fields[:3]+fields[captured:captured+3]+fields[-4:]''')
    replace("        assert mem[work+428:work+432]==bytes((height|128,77,oam_at&255,oam_at>>8))", '''        masks=[]
        for band in range(10,28):
            mask=0
            for i in range(3,64):
                top_y=oam[i*4]+1
                if 8<oam[i*4+3]<240 and top_y<=band*8+7 and top_y+height>band*8:mask|=1<<(i>>3)
            masks.append(mask)
        assert mem[work+370:work+388]==bytes(masks),(index,label,'group masks')
        group_compared+=18
        assert mem[work+428:work+432]==bytes((height|192,77,oam_at&255,oam_at>>8))''')
    old="        points=range(1,241) if a.smoke or index<4 else (1,8,16,80,88,136,176,223,239,240)"
    replace(old,old.replace('or index<4','or index<4 or label==\'full61\''))
    replace('        totals[label]=totals.get(label,0)+clocks', '''        for y in (range(80,224) if label=='full61' else [y for y in points if 80<=y<224]):
            low=(index*13+y)&31;high=(index*7+y)&31;match=index%14;scroll=(top^bottom^y)&255
            mem[fg_source:fg_source+8]=struct.pack('<H6B',oam_at,y,height,low,high,match,scroll)
            mem[fg_output-1:fg_output+308]=b'\\xa5'*309
            before=bytes(mem[work-1:work+449]);old_oam=bytes(mem[oam_at:oam_at+256])
            length,_=call('PO_NativeFieldForeground',{24:fg_source&255,25:fg_source>>8,22:fg_output&255,23:fg_output>>8,
                20:307&255,21:307>>8,18:work&255,19:work>>8})
            want=bytes((match,scroll))+foreground_key(oam,height,low,high,y)
            assert length==len(want) and mem[fg_output-1:fg_output+308]==b'\\xa5'+want+b'\\xa5'*(308-len(want)),(index,label,y,'foreground')
            assert mem[work-1:work+449]==before and mem[oam_at:oam_at+256]==old_oam
            fg_compared+=1
        totals[label]=totals.get(label,0)+clocks''')
    replace('    for path in (Path(__file__),source,', '''    # Neither cache version may be consumed by the other mapper/query pair.
    oam=bytes((255,0,0,0))*64;ok,_,args=prepare(oam,16,176,139);assert ok
    query={24:work&255,25:work>>8,22:oam_at&255,23:oam_at>>8,20:80,18:16,16:176,14:139}
    assert call('PO_NativeMapperBatch_LineHigh',query)[0]==255
    assert call('PO_NativeMapperBatch_Begin',args)[0]
    assert call('PO_NativeFieldBatch_LineHigh',query)[0]==255
    assert call('PO_NativeMapperBatch_LineHigh',query)[0]==1
    assert call('PO_NativeFieldBatch_Begin',args)[0]
    base=struct.pack('<H6B',oam_at,80,16,31,31,13,176)
    fg_args={24:fg_source&255,25:fg_source>>8,22:fg_output&255,23:fg_output>>8,20:307&255,21:307>>8,18:work&255,19:work>>8}
    context=bytes(mem);fg_invalid=0
    patches=[('source',0,0),('source',2,79),('source',2,224),('source',3,9),('source',3,8),
        ('source',4,32),('source',5,32),('source',6,14),('arg',24,0),('arg',22,0),('arg',18,0),
        ('arg',18,65535),('arg',20,306),('arg',20,0),('header',428,16|128),('header',429,78),
        ('header',430,(oam_at+1)&255),('global',0,0),('global',1,78)]
    for kind,offset,value in patches:
        mem[:]=context;mem[fg_source:fg_source+8]=base;arguments=dict(fg_args)
        if kind=='source':
            if offset==0:mem[fg_source:fg_source+2]=b'\\0\\0'
            else:mem[fg_source+offset]=value
        elif kind=='arg':arguments[offset]=value&255;arguments[offset+1]=value>>8
        elif kind=='header':mem[work+offset]=value
        else:put('po_epoch' if offset else 'po_native_prepare_open',value)
        mem[fg_output-1:fg_output+308]=b'\\xa5'*309
        assert call('PO_NativeFieldForeground',arguments)[0]==65535
        assert mem[fg_output-1:fg_output+308]==b'\\xa5'*309;fg_invalid+=1
    for path in (ROOT/'tools/test_native_field_batch.py',ROOT/'tools/generate_native_field_batch.py',ROOT/'src/NativeFieldBatch.h',ROOT/'src/NativeFieldBatchBase.inc',ROOT/'src/NativeFieldForeground.s',ROOT/'src/NativeMapperBatch.s',ROOT/'tools/native_row_inputs.py'):bind(path)
    for path in (Path(__file__),source,''')
    replace('fields=len(fields),', 'fields=len(fields),foreground_key_comparisons=fg_compared,foreground_invalid_cases=fg_invalid,group_mask_comparisons=group_compared,foreground_calls=fg_calls,maximum_foreground_clocks=fg_max,cache_version_cross_checks=4,')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_mapper_batch.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
