#!/usr/bin/env python3
"""Build the complete paired field-reuse path with real target fit checks."""
from pathlib import Path
from build_native_paired_renderer_avr import variant as previous,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]

def variant(source):
    source=previous(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    from generate_native_field_reuse_runner import generate as field_runner
    full=out/'NativeFieldReuseRenderer.c';full.write_text(field_runner())
    sources=[full if p.name=='NativeFightEvents.c' else p for p in sources]
    sources.append(ROOT/'src/NativeFieldReuseReference.c')
    for name in ('NativeFieldReuseRenderer.h','NativeFieldReuse.h'):bind(ROOT/'src'/name)
    bind(ROOT/'tools/generate_native_field_reuse_runner.py');bind(ROOT/'tools/build_native_field_reuse_renderer_avr.py')
    compiler=subprocess.check_output''')
    source=source.replace('-u,PO_NativeFightEvents_Run','-u,PO_NativeFieldReuse_Run,-u,PO_NativeFieldReuseReference_Init')
    return source
if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
