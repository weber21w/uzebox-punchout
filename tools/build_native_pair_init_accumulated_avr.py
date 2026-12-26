#!/usr/bin/env python3
"""Measure AVR accumulated outgoing arguments in the compact paired build."""
from pathlib import Path
from build_native_pair_init_avr import variant as previous,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]
def variant(source):
    source=previous(source,compact=True)
    before="'-Os','-mcall-prologues','-fno-inline-small-functions'";assert source.count(before)==1
    source=source.replace(before,"'-Os','-mcall-prologues','-maccumulate-args','-fno-inline-small-functions'")
    before="bind(ROOT/'tools/build_native_pair_init_avr.py')";assert source.count(before)==1
    source=source.replace(before,before+";bind(ROOT/'tools/build_native_pair_init_accumulated_avr.py')")
    return source
if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
