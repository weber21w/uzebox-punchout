#!/usr/bin/env python3
"""Execute the ASM row coordinator against unchanged captured C row plans."""
from pathlib import Path
from test_native_mapper_fight_rows_avr import variant as mapper_variant, FONT, EDGE, REFEREE

ROOT = Path(__file__).resolve().parents[1]


def variant(source):
    source = mapper_variant(source)
    old = "'NativeFightRowsMemoMapper.c','NativeMapperBatch.s'"
    assert source.count(old) == 1
    source = source.replace(old, "'NativeFightRowsAssembly.s','NativeFightRowsAssemblyABI.c','NativeMapperBatch.s'")
    source = source.replace('PO_NativeFightRows_MemoMapperBuild', 'PO_NativeFightRows_AssemblyBuild')
    old = '    for path,h in bindings.items():assert'
    assert source.count(old) == 1
    source = source.replace(old, "    for path in (ROOT/'tools/test_native_assembly_fight_rows_avr.py',ROOT/'src/NativeFightRowsAssembly.h'):bind(path)\n" + old)
    source = source.replace('per_field_ASM_mapper=True,', 'assembly_row_coordinator=True,per_field_ASM_mapper=True,')
    return source


if __name__ == '__main__':
    base = ROOT / 'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()), str(base), 'exec'),
         dict(__name__='__main__', __file__=str(base), FONT=FONT, EDGE=EDGE, REFEREE=REFEREE))
