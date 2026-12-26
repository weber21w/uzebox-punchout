#!/usr/bin/env python3
"""Verify band batching against pattern-address sprite/latch semantics."""
from pathlib import Path
from test_native_field_batch import variant as previous
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous(source)
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("source=ROOT/'src/NativeFieldBatch.s'","source=ROOT/'src/NativeFieldBands.s'")
    replace('{work+348,work+358}', '{work+348,work+357,work+358}')
    replace('values=bytes(mem[work+398:work+428]);want=[]',
        'values=bytes(mem[work+398:work+428]);want=[];expected_calls=[]')
    replace('expected=reference(oam,y,height)[inherited<<1]>>1;actual=', '''states=reference(oam,y,height)
            expected=states[inherited<<1]>>1
            if (states[0]>>1)!=(states[2]>>1):
                key=((y-1)>>3,viewport(oam,y-1,top,bottom)>>3)
                if not expected_calls or expected_calls[-1]!=key:expected_calls.append(key)
            actual=''')
    replace("count=mem[symbols['bg_calls']&65535];assert count<=31;bg_max=max(bg_max,count)",
        "count=mem[symbols['bg_calls']&65535];assert count==len(expected_calls)<=31,(index,label,count,expected_calls);bg_max=max(bg_max,count)")
    replace("        totals[label]=totals.get(label,0)+clocks", '''        counts=bytes(min(8,sum(oam[4*i]<=y<oam[4*i]+16 for i in range(64))) for y in range(240)) if height==16 else bytes(240)
        assert mem[work:work+240]==counts,(index,label,'saturated evaluation counts')
        assert mem[work+357]==255
        totals[label]=totals.get(label,0)+clocks''')
    replace('    for path,h in bindings.items():assert',
        "    for path in (ROOT/'tools/test_native_band_batch.py',ROOT/'tools/generate_native_band_batch.py',ROOT/'src/NativeFieldBandBase.inc'):bind(path)\n    for path,h in bindings.items():assert")
    replace('fields=len(fields),', 'fields=len(fields),exact_background_callback_counts=True,saturated_count_fields=len(fields),')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_mapper_batch.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
