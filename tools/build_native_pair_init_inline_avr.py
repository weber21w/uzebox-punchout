#!/usr/bin/env python3
"""Measure each small/once-called helper inlining choice independently."""
import sys
from pathlib import Path
from build_native_pair_init_avr import variant as previous,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]
def variant(source,mode):
    source=previous(source,compact=True)
    before="'-fno-inline-small-functions'," if mode=='small' else "'-fno-inline-functions-called-once',"
    assert source.count(before)==1;source=source.replace(before,'')
    before="bind(ROOT/'tools/build_native_pair_init_avr.py')";assert source.count(before)==1
    source=source.replace(before,before+";bind(ROOT/'tools/build_native_pair_init_inline_avr.py')")
    return source
if __name__=='__main__':
    options=[x for x in ('--small-inline','--once-inline') if x in sys.argv];assert len(options)==1
    mode=options[0][2:].split('-')[0];sys.argv.remove(options[0]);base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text(),mode),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
