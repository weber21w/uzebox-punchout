#!/usr/bin/env python3
"""Execute the eight-lane mapper against original pattern fetch semantics."""
from pathlib import Path
from test_native_band_batch import variant as previous
ROOT=Path(__file__).resolve().parents[1]

def variant(source):
    source=previous(source)
    old="source=ROOT/'src/NativeFieldBands.s'";assert source.count(old)==1
    source=source.replace(old,"source=ROOT/'src/NativeFieldBitplanes.s'")
    old="assert mem[work:work+240]==counts,(index,label,'saturated evaluation counts')"
    new="""gotcounts=bytes(sum(((mem[work+30*bit+(y>>3)]>>(y&7))&1)<<bit for bit in range(4)) for y in range(240))
        assert gotcounts==counts,(index,label,'bitplane saturated evaluation counts')
        assert mem[work+120:work+240]==b'\\xa5'*120"""
    assert source.count(old)==1;source=source.replace(old,new)
    old='    for path,h in bindings.items():assert'
    assert source.count(old)==1
    source=source.replace(old,"    for path in (ROOT/'tools/test_native_field_bitplanes.py',ROOT/'tools/generate_native_field_bitplanes.py',ROOT/'src/NativeFieldBitplanes.inc'):bind(path)\n"+old)
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_mapper_batch.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
