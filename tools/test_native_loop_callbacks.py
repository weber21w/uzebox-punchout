#!/usr/bin/env python3
"""Exercise actual callback rejection/expiry and wide fallback returns."""
from pathlib import Path
from test_native_event_stream_avr import variant

ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py';source=variant(base.read_text())
    old='    markers={};profile=Counter();before_consume=None;foreground_stores=[];semantic_rows=[];bus_traffic=Counter()'
    assert source.count(old)==1
    source=source.replace(old,'''    visit_at=symbols['PO_NativeFightRows_Visit']
    visit_calls=sorted(pc for pc,(op,operands,width,target) in program.items()
        if visit_at<=pc<symbols['PO_NativeFightRows_TraversalBuild'] and op=='icall')
    assert len(visit_calls)==2
    phase0_return=visit_calls[0]+program[visit_calls[0]][2]
'''+old)
    old='            nonlocal before_consume,foreground_stores,semantic_rows';assert source.count(old)==1
    source=source.replace(old,old+',fault_seen')
    old="            if name!='PO_NativeFightEvents_Run':return";assert source.count(old)==1
    source=source.replace(old,old+'''
            if fault and fault[0]=='callback' and not fault_seen and pc==symbols['PO_NativeFightStream_VisitAsm']:
                if registers[22]==fault[1] and registers[20]==fault[2]:
                    fault_seen=True
                    if fault[3]=='reject':memory[PLAN+8]=0
                    elif fault[3]=='epoch':memory[symbols['po_epoch']&65535]=78
                    else:memory[symbols['po_native_prepare_open']&65535]=0
            if fault and fault[0]=='wide' and not fault_seen and pc==phase0_return:
                fault_seen=True
                row=registers[8]|registers[9]<<8
                memory[row+2]=1
''')
    old="        print('PASS native prepare faults',len(fault_cases),flush=True)";assert source.count(old)==1
    source=source.replace(old,'''        for y in (80,81,87,88,135,136,191,223):
            for phase in (0,1):
                for event in ('reject','epoch','close'):
                    restore(cold_mem,cold_image);mem[FIELD:FIELD+4]=b'\\xa5'*4
                    fault=('callback',y,phase,event);fault_seen=False
                    ok,c=call('PO_NativeFightEvents_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
                    assert fault_seen and not ok and mem[FIELD:FIELD+4]==b'\\xa5'*4,(y,phase,event)
                    assert mem[PLAN+8]==0 and mem[COMMANDS+46]==args.capacity
                    fault_cases.append(dict(phase='callback',y=y,callback_phase=phase,event=event));fault=None
        restore(cold_mem,cold_image);mem[FIELD:FIELD+4]=b'\\xa5'*4
        fault=('wide',0,0,'wide');fault_seen=False
        ok,c=call('PO_NativeFightEvents_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
        assert fault_seen and not ok and mem[FIELD:FIELD+4]==b'\\xa5'*4
        assert mem[PLAN+8]==0 and mem[COMMANDS+46]==args.capacity
        fault_cases.append(dict(phase='callback-wide-id',event='reject'));fault=None
'''+old)
    old='    for path,digest in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_loop_callbacks.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
