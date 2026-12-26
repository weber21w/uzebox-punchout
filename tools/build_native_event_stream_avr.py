#!/usr/bin/env python3
"""Select exact per-field foreground events in the native stream pipeline."""
from pathlib import Path
from build_native_stream_avr import variant as previous_variant,FONT,EDGE,REFEREE

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous_variant(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    replacements={'NativeFightStream.c':'NativeFightEvents.c','NativeFieldBatch.s':'NativeFieldEvents.s',
        'NativeFightRowsTraversal.s':'NativeFightRowsEvents.s'}
    sources=[ROOT/'src'/replacements[p.name] if p.name in replacements else p for p in sources]
    sources += [ROOT/'src/NativeFieldForegroundMemo.s',ROOT/'src/NativeFightEventsABI.c']
    for name in ('NativeFightEvents.h','NativeFieldEventsBase.inc','NativeFightRowsEventsBase.inc'):bind(ROOT/'src'/name)
    bind(ROOT/'tools/generate_native_event_rows.py');bind(ROOT/'tools/build_native_event_stream_avr.py')
    compiler=subprocess.check_output''')
    source=source.replace(',-u,PO_NativeFightStream_Run',',-u,PO_NativeFightEvents_Run')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
        dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
