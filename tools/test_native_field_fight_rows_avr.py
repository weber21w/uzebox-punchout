#!/usr/bin/env python3
"""Measure real joined rows with versioned field mapper and foreground groups."""
from pathlib import Path
from test_native_actor_fight_rows_avr import variant as actor_variant,FONT,EDGE,REFEREE

ROOT=Path(__file__).resolve().parents[1]


def field_variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("'NativeFightRowsActor.s','NativeActorDecode.s'", "'NativeFightRowsField.s','NativeFieldForeground.s','NativeActorDecode.s'")
    replace("'NativeMapperBatch.s'", "'NativeFieldBatch.s'")
    source=source.replace('PO_NativeFightRows_ActorBuild','PO_NativeFightRows_FieldBuild')
    source=source.replace('PO_NativeMapperBatch_Begin','PO_NativeFieldBatch_Begin')
    source=source.replace('PO_NativeMapperBatch_LineHigh','PO_NativeFieldBatch_LineHigh')
    replace('assembly_actor_decoder=True,', 'field_foreground_groups=True,assembly_actor_decoder=True,')
    replace('    for path,h in bindings.items():assert',
        "    for path in (ROOT/'tools/test_native_field_fight_rows_avr.py',ROOT/'tools/generate_native_field_batch.py',ROOT/'src/NativeFieldBatch.h',ROOT/'src/NativeFieldBatchBase.inc',ROOT/'src/NativeFightRowsFieldBase.inc'):bind(path)\n    for path,h in bindings.items():assert")
    return source


def variant(source):return field_variant(actor_variant(source))


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
