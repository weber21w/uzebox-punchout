#!/usr/bin/env python3
"""Compare exact saved-v97/new streaming callback RAM/SPI behavior on AVR."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('from generate_native_batched_plan import choices', '''import re

def choices(capacity):
    data=(Path(__file__).resolve().parents[1]/'src/NativeFightStreamLayouts.inc').read_text().split('*/',1)[1]
    return list(map(int,re.findall(r'\\d+',data)))[capacity//10-1]''')
    replace("((args.prepared,'PO_NativeFightPlan_VisitAsm'),(args.reference,'visit'))",
            "((args.prepared,'PO_NativeFightStream_VisitAsm'),(args.reference,'PO_NativeFightStream_VisitAsm'))")
    replace('((COMMANDS,50),(FG,6),(CACHE,20),(RECORDS,16))','((FG,6),(CACHE,20),(RECORDS,16))')
    replace('bytes(bus.image),bus.reads,bus.stores,seen,transfers)',
            'bytes(bus.image),bus.reads,bus.stores,seen,transfers,bytes(mem[COMMANDS:COMMANDS+50]))')
    replace("values['error'],values['state_phase'],values['rows'],values['used'],values['limit'],0)",
            "values['error'],values['state_phase'],values['rows'],capacity,values['limit']&7,0)")
    replace('ram[COMMANDS+46]=capacity','ram[COMMANDS+46]=(limit>>3)*10')
    replace("digest.update(hashlib.sha256(result[4]).digest())",
            "digest.update(hashlib.sha256(result[4]).digest()+result[9])")
    replace("        case(capacity,(choices(capacity)>>3)-1,1,'write-range',{'command':65535})\n",'')
    replace("        if rng.randrange(4)==0:changes['used']=rng.randrange(capacity-8)\n",'')
    replace('original_v90_C_callback_executed=True,',
            'original_v90_C_callback_executed=False,executed_v97_and_new_ASM_callbacks=True,phase1_uses_unready_Push_fixture=True,')
    replace('    for path,sha in bindings.items():assert',
            "    bind(ROOT/'tools/test_native_dispatch_callback.py');bind(ROOT/'src/NativeFightStreamLayouts.inc')\n    for path,sha in bindings.items():assert")
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_plan_visit_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
