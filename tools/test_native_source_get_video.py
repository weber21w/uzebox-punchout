#!/usr/bin/env python3
"""Exercise assembly sealed cache Get through the full paired SPI/ISR suite."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def get_variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("'PunchOutNativeSourcePair.c','NativeSourcePairBridge.c'", "'NativeSourcePairGetSupport.c','NativeSourcePairGet.s','NativeSourcePairBridge.c'")
    replace("roots=['PO_NativeSourcePair_IsCurrent'", "roots=['PO_NativeSourcePair_GetReference','PO_NativeSourcePair_Get','PO_NativeSourcePair_IsCurrent'")
    replace("        paired_cache=True", "        assembly_sealed_Get=True,paired_cache=True")
    replace("    for path,digest in bindings.items():assert", "    for path in (ROOT/'tools/test_native_source_get_video.py',ROOT/'src/PunchOutNativeSourcePair.c'):bind(path)\n    for path,digest in bindings.items():assert")
    return source

def main():
    base=ROOT/'tools/test_native_source_pair_video.py';source=base.read_text()
    old="    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))";assert source.count(old)==1
    source=source.replace(old,'    source=get_variant(source)\n'+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base),get_variant=get_variant))
if __name__=='__main__':main()
