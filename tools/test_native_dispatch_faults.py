#!/usr/bin/env python3
"""Expire epoch/open at the real cached-input leaf return in full preparation."""
from pathlib import Path
from test_native_class_stream_avr import variant
ROOT=Path(__file__).resolve().parents[1]

if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py';source=variant(base.read_text())
    old="    reuse_ret=symbols['PO_NativeFightRows_ClassReuse']";assert source.count(old)==1
    source=source.replace(old,'''    dispatch_leaf_returns=[pc for pc,op in program.items() if op[0]=='ret'
        and all(program.get(pc-2*(i+1),('',[]))[:2]==('pop',[f'r{14+i}']) for i in range(4))
        and symbols['PO_NativeFightStream_VisitAsm']<=pc]
    assert len(dispatch_leaf_returns)==1
    dispatch_leaf_return=dispatch_leaf_returns[0]
'''+old)
    old='            nonlocal before_consume,foreground_stores,semantic_rows,class_pending';assert source.count(old)==1
    source=source.replace(old,old+',fault_seen')
    old="            if last[0] is not None:profile";assert source.count(old)==1
    source=source.replace(old,'''            if fault and fault[0]=='dispatch-leaf-return' and not fault_seen and pc==dispatch_leaf_return:
                if memory[PLAN+9]+80==81:
                    assert registers[0]==0 and registers[24]==1,'Not a successful cached leaf'
                    fault_seen=True
                    if fault[3]=='epoch':memory[symbols['po_epoch']&65535]=78
                    else:memory[symbols['po_native_prepare_open']&65535]=0
'''+old)
    begin=source.index("        tags=int.from_bytes(cold_mem[CACHE+8:CACHE+12],'little')")
    end=source.index("        print('PASS native prepare faults'",begin)
    source=source[:begin]+'''        for event in ('epoch','close'):
            restore(cold_mem,cold_image);mem[FIELD:FIELD+4]=b'\\xa5'*4
            fault=('dispatch-leaf-return',81,0,event);fault_seen=False
            ok,c=call('PO_NativeFightEvents_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
            assert fault_seen and not ok and mem[FIELD:FIELD+4]==b'\\xa5'*4
            assert mem[PLAN+8]==0 and mem[COMMANDS+46]==args.capacity
            fault_cases.append(dict(phase='dispatch-leaf-return',y=81,event=event));fault=None
'''+source[end:]
    old='    for path,digest in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_dispatch_faults.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
