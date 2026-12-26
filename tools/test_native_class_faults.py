#!/usr/bin/env python3
"""Expire real preparation at a reused-class helper return before drawing."""
from pathlib import Path
from test_native_class_stream_avr import variant
ROOT=Path(__file__).resolve().parents[1]

if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py';source=variant(base.read_text())
    old='            nonlocal before_consume,foreground_stores,semantic_rows,class_pending';assert source.count(old)==1
    source=source.replace(old,old+',fault_seen')
    old="            if last[0] is not None:profile";assert source.count(old)==1
    source=source.replace(old,'''            if fault and fault[0]=='reuse-return' and not fault_seen and pc==reuse_ret:
                frame=registers[28]|registers[29]<<8
                if memory[frame+38]==fault[1]:
                    assert registers[24]==1,'Fault target did not reuse classes'
                    fault_seen=True
                    if fault[3]=='epoch':memory[symbols['po_epoch']&65535]=78
                    else:memory[symbols['po_native_prepare_open']&65535]=0
'''+old)
    begin=source.index("        tags=int.from_bytes(cold_mem[CACHE+8:CACHE+12],'little')")
    end=source.index("        print('PASS native prepare faults'",begin)
    source=source[:begin]+'''        reused_y=[y for y,reused in class_rows if reused]
        # Select actual completed reuse sites: the viewport split may force
        # a fresh classification on an otherwise adjacent fine row.
        for y in (reused_y[0],next(y for y in reused_y if y>=88)):
            for event in ('epoch','close'):
                restore(cold_mem,cold_image);mem[FIELD:FIELD+4]=b'\\xa5'*4
                fault=('reuse-return',y,0,event);fault_seen=False
                ok,c=call('PO_NativeFightEvents_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
                assert fault_seen and not ok and mem[FIELD:FIELD+4]==b'\\xa5'*4
                assert mem[PLAN+8]==0 and mem[COMMANDS+46]==args.capacity
                fault_cases.append(dict(phase='class-reuse-return',y=y,event=event));fault=None
'''+source[end:]
    old='    for path,digest in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_class_faults.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
