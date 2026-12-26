#!/usr/bin/env python3
"""Build native streaming with concurrent caller-owned row/hash arenas."""
from pathlib import Path
from build_native_plan_assembly_avr import variant as previous_variant,FONT,EDGE,REFEREE

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous_variant(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    sources=[ROOT/'src/NativeFightStreamInit.c' if p.name=='NativeFightPlanAssembly.c' else p for p in sources
        if p.name not in ('NativeFightPrepare.c','NativeFightPlanVisit.s')]
    sources += [ROOT/'src/NativeFightStream.c',ROOT/'src/NativeFightStreamVisit.s',ROOT/'src/NativeFightStreamABI.c']
    bind(ROOT/'src/NativeFightStream.h');bind(ROOT/'src/NativeFightStreamLayouts.inc')
    bind(ROOT/'tools/generate_native_stream.py');bind(ROOT/'tools/build_native_stream_avr.py')
    compiler=subprocess.check_output''')
    source=source.replace(',-u,PO_NativeFightPlan_Stage','').replace(',-u,PO_NativeFightPlan_Consume','')
    source=source.replace(',-u,PO_NativeFightPrepare_Run',',-u,PO_NativeFightStream_Run')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
        dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
