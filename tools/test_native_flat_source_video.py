#!/usr/bin/env python3
"""Execute flat-index complete-source preparation and paired raster tests."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def flat_variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("'PunchOutNativeSourcePair.c'", "'NativeSourcePairFlat.c'")
    replace("'NativeSourceProbe.s'", "'NativeSourceFlatProbe.s'")
    old="""                bucket=(rid^(rid>>4)^(rid>>8)^(rid>>12))&15
                mem[work+304+slot]=mem[work+288+bucket];mem[work+288+bucket]=slot"""
    new="""                bucket=(((rid&255)^(rid>>8))*73)&255
                if bucket>=160:bucket-=160
                while mem[work+288+bucket]!=255:bucket=(bucket+1)%160
                mem[work+288+bucket]=slot"""
    replace(old,new)
    replace("        all_nonzero_sources_retained=True", "        flat_source_index=True,hash_index_bytes=160,all_nonzero_sources_retained=True")
    replace("    for path,digest in bindings.items():assert", "    bind(ROOT/'tools/test_native_flat_source_video.py')\n    for path,digest in bindings.items():assert")
    replace("print('PASS complete-source paired field',scenario,clocks,flush=True)", "print('PASS flat-index complete-source field',scenario,clocks,flush=True)")
    return source


def main():
    base=ROOT/'tools/test_native_retained_source_video.py';source=base.read_text()
    old='    return source\n'
    assert source.count(old)==1
    source=source.replace(old,'    return flat_variant(source)\n')
    old="retained_variant=retained_variant))"
    assert source.count(old)==1
    source=source.replace(old,"retained_variant=retained_variant))")
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base),flat_variant=flat_variant))


if __name__=='__main__':main()
