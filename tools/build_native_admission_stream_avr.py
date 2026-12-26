#!/usr/bin/env python3
"""Select exact front-sprite admission caching in immutable ASM traversal."""
from pathlib import Path
from build_native_loop_stream_avr import variant as previous_variant,FONT,EDGE,REFEREE

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous_variant(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    replacements={'NativeFightRowsLoop.s':'NativeFightRowsAdmission.s',
        'NativeFieldEvents.s':'NativeFieldAdmission.s','NativeFieldForegroundMemo.s':'NativeFieldForegroundAdmission.s'}
    sources=[ROOT/'src'/replacements[p.name] if p.name in replacements else p for p in sources]
    key_code=bind(ROOT/'src/PunchOutNativeRow.c').decode()
    signature='u8 PO_NativeRow_Key(';assert key_code.count(signature)==1
    key=out/'NativeAdmissionRowKey.c'
    key.write_text(key_code.replace(signature,'__attribute__((section(".native_fg_key"),noinline)) '+signature));bind(key)
    support=out/'NativeRowForegroundSupport.c'
    support.write_text(bind(ROOT/'src/NativeRowForegroundSupport.c').decode().replace(
        '#include "PunchOutNativeRow.c"','#include "NativeAdmissionRowKey.c"'));bind(support)
    assert any(p.name=='NativeRowForegroundSupport.c' for p in sources)
    sources=[support if p.name=='NativeRowForegroundSupport.c' else p for p in sources]
    sources.append(ROOT/'src/NativeActorAdmission.s')
    for name in ('NativeFightRowsAdmissionBase.inc','NativeFieldAdmissionBase.inc'):bind(ROOT/'src'/name)
    bind(ROOT/'tools/generate_native_admission.py');bind(ROOT/'tools/build_native_admission_stream_avr.py')
    compiler=subprocess.check_output''')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
        dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
