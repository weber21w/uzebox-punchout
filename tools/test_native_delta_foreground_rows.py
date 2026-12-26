#!/usr/bin/env python3
"""Execute incremental and full fallback foreground paths on all22 fixtures."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def delta_variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("'NativeForegroundRowsCached.c','NativeForegroundCacheCheck.s'", "'NativeForegroundRowsDelta.c','NativeForegroundCacheCheck.s','NativeForegroundDeltaMark.s'")
    replace("roots=['PO_NativeForegroundVector_ReadChecked'", "roots=['PO_NativeForegroundRows_FillUncached','PO_NativeForegroundDelta_Mark','PO_NativeForegroundVector_ReadChecked'")
    source=source.replace('work+324','work+342').replace('work+325','work+343').replace('*326','*344').replace('*324','*342')
    replace('0x640,0x680,0x700,0x800,0x900','0x640,0x680,0x700,0x800,0x920')
    replace('18:324&255,19:324>>8','18:342&255,19:342>>8')
    replace('workspace_bytes=324','workspace_bytes=342')
    replace("    for path,h in bindings.items():assert", "    for p in (ROOT/'tools/test_native_delta_foreground_rows.py',ROOT/'tools/test_native_cached_foreground_rows.py'):bind(p)\n    for path,h in bindings.items():assert")
    replace('exact_input_cache=True','incremental_foreground=True,small_capacity_full_fallback=True,exact_input_cache=True')
    return source

def main():
    base=ROOT/'tools/test_native_cached_foreground_rows.py';source=base.read_text()
    old='    return source\n';assert source.count(old)==1
    source=source.replace(old,'    return delta_variant(source)\n')
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base),delta_variant=delta_variant))
if __name__=='__main__':main()
