#!/usr/bin/env python3
"""Link the v106 paired renderer with ASM metadata lookup for full-field tests."""
from pathlib import Path
from build_native_paired_renderer_avr import variant as previous,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]
def variant(source):
    source=previous(source)
    before='    compiler=subprocess.check_output';assert source.count(before)==1
    source=source.replace(before,'''    sources=[ROOT/'src/NativeRowLookup.s' if p.name=='PunchOutNativeRowLookup.c' else p for p in sources if p.name!='PunchOutNativeRowExtended.c']
    bind(ROOT/'tools/build_native_lookup_paired_avr.py')
    compiler=subprocess.check_output''')
    return source
if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
