#!/usr/bin/env python3
"""Execute ASM actor conversion inside the unchanged versioned field producer."""
from pathlib import Path
from test_native_field_fight_rows_avr import variant as field_variant,FONT,EDGE,REFEREE

ROOT=Path(__file__).resolve().parents[1]


def placed_variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("'NativeFightRowsField.s','NativeFieldForeground.s'", "'NativeFightRowsPlaced.s','NativeActorRow.s','NativeFieldForeground.s'")
    source=source.replace('PO_NativeFightRows_FieldBuild','PO_NativeFightRows_PlacedBuild')
    replace('field_foreground_groups=True,','assembly_actor_conversion=True,field_foreground_groups=True,')
    replace('    for path,h in bindings.items():assert',
        "    for path in (ROOT/'tools/test_native_placed_fight_rows_avr.py',ROOT/'src/NativeActorRow.h'):bind(path)\n    for path,h in bindings.items():assert")
    return source


def variant(source):return placed_variant(field_variant(source))


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
