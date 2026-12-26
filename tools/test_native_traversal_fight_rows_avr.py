#!/usr/bin/env python3
"""Run the established exact row suite on the shared traversal coordinator."""
from pathlib import Path
from test_native_admitted_fight_rows_avr import variant as admitted_variant,FONT,EDGE,REFEREE

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=admitted_variant(source)
    old="'NativeFightRowsAdmitted.s','NativeActorFind.s'"
    assert source.count(old)==1
    source=source.replace(old,"'NativeFightRowsTraversal.s','NativeActorFind.s'")
    source=source.replace('PO_NativeFightRows_AdmittedBuild','PO_NativeFightRows_TraversalBuild')
    old='    for path,h in bindings.items():assert'
    assert source.count(old)==1
    source=source.replace(old,"    for path in (ROOT/'tools/test_native_traversal_fight_rows_avr.py',ROOT/'tools/generate_native_traversal_rows.py',ROOT/'src/NativeFightRowsTraversalBase.inc',ROOT/'src/NativeFightTraversal.h'):bind(path)\n"+old)
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
