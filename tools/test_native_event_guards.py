#!/usr/bin/env python3
from pathlib import Path
from test_native_stream_guards import variant as guards
from test_native_event_stream_avr import adapt

ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py';source=adapt(guards(base.read_text()))
    old="        print('PASS native prepare faults',len(fault_cases),flush=True)";assert source.count(old)==1
    source=source.replace(old,"        invalid('output-events-alias',to=PLAN+13)\n        invalid('batch-events-alias',COMMANDS+2,PLAN+13)\n        invalid('reader-cache-events-alias',READER,PLAN+13)\n"+old)
    old='    for path,digest in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_event_guards.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
