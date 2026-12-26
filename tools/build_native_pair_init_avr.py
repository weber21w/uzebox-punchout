#!/usr/bin/env python3
"""Select exact paired Init ASM in combined CF01/lookup renderer."""
import sys
from pathlib import Path
from build_native_row_lookup_avr import variant as previous,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]
def variant(source,compact=False):
    source=previous(source)
    before='    compiler=subprocess.check_output';assert source.count(before)==1
    source=source.replace(before,'''    sources=[ROOT/'src/NativePairPlanInit.s' if p.name=='NativeFightStreamInit.c' else p for p in sources]
    bind(ROOT/'tools/build_native_pair_init_avr.py')
    compiler=subprocess.check_output''')
    if compact:
        before="'-Os','-mcall-prologues','-flto'";assert source.count(before)==1
        source=source.replace(before,"'-Os','-mcall-prologues','-fno-inline-small-functions','-fno-inline-functions-called-once','-flto'")
    return source
if __name__=='__main__':
    compact='--compact' in sys.argv
    if compact:sys.argv.remove('--compact')
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text(),compact),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
