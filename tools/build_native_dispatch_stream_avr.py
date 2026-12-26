#!/usr/bin/env python3
"""Select leaf cached-input and reduced-frame checked-output callback paths."""
from pathlib import Path
from build_native_class_stream_avr import variant as previous_variant,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous_variant(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    sources=[ROOT/'src/NativeFightStreamDispatch.s' if p.name=='NativeFightStreamVisit.s' else p for p in sources]
    bind(ROOT/'src/NativeFightStreamVisit.s');bind(ROOT/'tools/build_native_dispatch_stream_avr.py')
    compiler=subprocess.check_output''')
    # Retain the same externally visible provider ABI as the v97 callback,
    # whose unused write branch also kept this symbol visible to LTO.
    old='-u,PO_NativeFightEvents_Run';assert source.count(old)==1
    source=source.replace(old,old+',-u,PO_NativeSourceCache_Write')
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
        dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
