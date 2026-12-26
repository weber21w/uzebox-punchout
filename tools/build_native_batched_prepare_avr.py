#!/usr/bin/env python3
"""Select bounded FG prefetch in the complete native preparation pipeline."""
from pathlib import Path
from build_native_fight_prepare_avr import variant as prepare_variant,FONT,EDGE,REFEREE

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=prepare_variant(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    sources=[ROOT/'src/NativeFightPlanBatched.c' if p.name=='NativeFightPlan.c' else p for p in sources]
    bind(ROOT/'tools/build_native_batched_prepare_avr.py');bind(ROOT/'tools/generate_native_batched_plan.py')
    compiler=subprocess.check_output''')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
