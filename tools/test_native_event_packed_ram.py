#!/usr/bin/env python3
from pathlib import Path
from test_native_event_stream_avr import variant

ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py';source=variant(base.read_text())
    old='0x740,0x780,0x7a0,0x7c0,0x800,0x900,0xa20';assert source.count(old)==1
    source=source.replace(old,'0x740,0x780,0x7a0,0x7c0,0x3c2,0x900,0xa20')
    old='    for path,digest in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_event_packed_ram.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
