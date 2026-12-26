#!/usr/bin/env python3
"""Use native stream proofs with the caller-owned foreground event context."""
from pathlib import Path
from test_native_stream_avr import variant as previous_variant

ROOT=Path(__file__).resolve().parents[1]


def adapt(source):
    source=source.replace('PO_NativeFightStream_Run','PO_NativeFightEvents_Run')
    old='(PLAN,13)';assert source.count(old)==1;source=source.replace(old,'(PLAN,31)')
    old='    for path,digest in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_event_stream_avr.py')\n"+old)
    old="            if pc==symbols['PO_NativeDirectCommands_Begin']:\n                assert bus.port"
    assert source.count(old)==1
    source=source.replace(old,"            if pc==symbols['PO_NativeDirectCommands_Begin']:\n                assert memory[WORK+390]==0 and int.from_bytes(memory[WORK+388:WORK+390],'little')==PLAN+13\n                assert bus.port")
    return source


def variant(source):return adapt(previous_variant(source))


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
