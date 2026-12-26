#!/usr/bin/env python3
"""Execute ASM actor admission with the real metadata fallback and SPI."""
from pathlib import Path
from test_native_placed_fight_rows_avr import variant as placed_variant,FONT,EDGE,REFEREE

ROOT=Path(__file__).resolve().parents[1]


def admitted_variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("'NativeFightRowsPlaced.s','NativeActorRow.s'", "'NativeFightRowsAdmitted.s','NativeActorFind.s','NativeActorRow.s'")
    source=source.replace('PO_NativeFightRows_PlacedBuild','PO_NativeFightRows_AdmittedBuild')
    replace('assembly_actor_conversion=True,','assembly_actor_admission=True,assembly_actor_conversion=True,')
    replace('    for path,h in bindings.items():assert',
        "    for path in (ROOT/'tools/test_native_admitted_fight_rows_avr.py',ROOT/'src/NativeActorFind.h'):bind(path)\n    for path,h in bindings.items():assert")
    return source


def variant(source):return admitted_variant(placed_variant(source))


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
