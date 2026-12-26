#!/usr/bin/env python3
"""Measure the assembly FG62 matcher in real AVR interval preparation."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    base=ROOT/'tools/test_native_foreground_rows.py'
    source=base.read_text()
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("names=['PunchOutNativeForegroundIndex.c'", "names=['NativeForegroundVectorFind.s','NativeForegroundVectorFindSupport.c','PunchOutNativeForegroundIndex.c'")
    replace("renames={'PunchOutNativeForeground.c'", "renames={'PunchOutNativeForegroundVector.c':'PO_NativeForegroundVector_Find','PunchOutNativeForeground.c'")
    replace("lookup_and_coordinator_still_C=True", "lookup_and_coordinator_still_C=False,assembly_matching=True,checked_IO_and_coordinator_still_C=True")
    replace("for path,h in bindings.items():assert", "for path in (ROOT/'tools/test_native_foreground_rows_matcher.py',ROOT/'tools/test_native_foreground_rows.py'):bind(path)\n    for path,h in bindings.items():assert")
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))

if __name__=='__main__':main()
