#!/usr/bin/env python3
"""Expire admission at an actual memo-hit return in a complete preparation."""
from pathlib import Path
from test_native_event_stream_avr import variant as events

ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py';source=events(base.read_text())
    old='    markers={};profile=Counter();before_consume=None;foreground_stores=[];semantic_rows=[];bus_traffic=Counter()'
    assert source.count(old)==1
    source=source.replace(old,'''    memo_ret=symbols['PO_NativeFieldForeground_Memo']
    while program[memo_ret][0]!='ret':memo_ret+=program[memo_ret][2]
'''+old)
    old='            nonlocal before_consume,foreground_stores,semantic_rows';assert source.count(old)==1
    source=source.replace(old,old+',fault_seen')
    old="            if name!='PO_NativeFightEvents_Run':return";assert source.count(old)==1
    source=source.replace(old,old+'''
            if fault and fault[0]=='cpu' and not fault_seen and pc==memo_ret:
                fault_seen=True
                key='po_epoch' if fault[3]=='epoch' else 'po_native_prepare_open'
                memory[symbols[key]&65535]=78 if fault[3]=='epoch' else 0
''')
    old="        print('PASS native prepare faults',len(fault_cases),flush=True)";assert source.count(old)==1
    source=source.replace(old,'''        for event in ('epoch','close'):
            restore(cold_mem,cold_image);mem[FIELD:FIELD+4]=b'\\xa5'*4
            fault=('cpu',0,0,event);fault_seen=False
            ok,c=call('PO_NativeFightEvents_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
            assert fault_seen and not ok and mem[FIELD:FIELD+4]==b'\\xa5'*4
            assert mem[PLAN+8]==0 and mem[COMMANDS+46]==args.capacity
            fault_cases.append(dict(phase='memo-hit-return',event=event));fault=None
'''+old)
    old='    for path,digest in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_event_instruction_faults.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
