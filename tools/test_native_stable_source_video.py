#!/usr/bin/env python3
"""Repeat paired source/Get/Push/publication and full ISR tests on stable FG."""
from pathlib import Path
from test_native_source_get_video import get_variant
ROOT=Path(__file__).resolve().parents[1]


def stable_variant(source):
    source=get_variant(source)
    old="'NativeSourcePairGetSupport.c','NativeSourcePairGet.s'"
    assert source.count(old)==1
    source=source.replace(old,"'NativeSourcePairStableGetSupport.c','NativeSourcePairGet.s'")
    old="    for path,digest in bindings.items():assert"
    assert source.count(old)==1
    source=source.replace(old,"    for path in (ROOT/'tools/test_native_stable_source_video.py',ROOT/'tools/test_native_source_get_video.py'):bind(path)\n"+old)
    return source


def main():
    base=ROOT/'tools/test_native_source_pair_video.py';source=base.read_text()
    old="    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))";assert source.count(old)==1
    source=source.replace(old,'    source=stable_variant(source)\n'+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base),stable_variant=stable_variant))


if __name__=='__main__':main()
