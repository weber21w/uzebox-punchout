#!/usr/bin/env python3
from pathlib import Path
from test_native_event_stream_avr import variant as previous

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous(source)
    old="assert memory[WORK+390]==0 and int.from_bytes(memory[WORK+388:WORK+390],'little')==PLAN+13"
    assert source.count(old)==1
    source=source.replace(old,old+" and memory[WORK+357]==255")
    old='    for path,digest in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_admission_stream_avr.py')\n"+old)
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
