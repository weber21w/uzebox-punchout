#!/usr/bin/env python3
"""Build complete preparation with the bounded ASM staging callback."""
from pathlib import Path
from build_native_batched_prepare_avr import variant as batched_variant,FONT,EDGE,REFEREE

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=batched_variant(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    sources=[ROOT/'src/NativeFightPlanAssembly.c' if p.name=='NativeFightPlanBatched.c' else p for p in sources]
    sources += [ROOT/'src/NativeFightPlanVisit.s',ROOT/'src/NativeFightPlanVisitABI.c']
    bind(ROOT/'src/NativeFightPlanBatched.c');bind(ROOT/'tools/generate_native_plan_assembly.py')
    bind(ROOT/'tools/build_native_plan_assembly_avr.py')
    compiler=subprocess.check_output''')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
