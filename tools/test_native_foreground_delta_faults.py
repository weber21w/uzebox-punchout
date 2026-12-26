#!/usr/bin/env python3
"""Run the cache fault protocol on incremental partial-row writes."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    base=ROOT/'tools/test_native_foreground_cache_faults.py';source=base.read_text()
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('0x640,0x680,0x700,0x800,0x900','0x640,0x680,0x700,0x800,0x920')
    replace('18:324&255,19:324>>8','18:342&255,19:342>>8')
    source=source.replace('work+324','work+342').replace('*324','*342')
    replace("stage=report(a.stage/'validation.json');assert stage['exact_input_cache']", "stage=report(a.stage/'validation.json');assert stage['exact_input_cache'] and stage['incremental_foreground']")
    replace("partial_private_table_write_exercised=True", "incremental_partial_write_exercised=True,workspace_bytes=342,partial_private_table_write_exercised=True")
    replace("    for p,h in bindings.items():assert", "    bind(ROOT/'tools/test_native_foreground_delta_faults.py')\n    for p,h in bindings.items():assert")
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
if __name__=='__main__':main()
