#!/usr/bin/env python3
"""Reject later-segment collisions with pose/snapshot storage before writes."""
from pathlib import Path
from test_native_fight_prepare_avr import variant as prepare_variant

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=prepare_variant(source)
    old="        print('PASS native prepare faults',len(fault_cases),flush=True)"
    assert source.count(old)==1
    source=source.replace(old,'''        for label,target in (('later-segment-pose',pose),('later-segment-snapshot',layout['native_foreground_cache']['tail_address'])):
            restore(cold_mem,cold_image);mem[FIELD:FIELD+4]=b'\\xa5'*4
            original=int.from_bytes(bus.image[31232+447:31232+450],'little')
            raw=bytearray(43);raw[:4]=b'PT52';struct.pack_into('<HBB',raw,4,44,2,match)
            struct.pack_into('<H',raw,8,0);raw[10:13]=original.to_bytes(3,'little');struct.pack_into('<H',raw,13,43)
            struct.pack_into('<H',raw,15,22);raw[17:20]=target.to_bytes(3,'little');struct.pack_into('<H',raw,20,22)
            bus.image[31232+437:31232+480]=raw
            ok,c=call('PO_NativeFightPrepare_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
            assert not ok and mem[INDEX+21]==1 and not bus.stores
            assert mem[FIELD:FIELD+4]==b'\\xa5'*4 and mem[PLAN+8]==0
            fault_cases.append(dict(phase=label,event='format-reject-before-write'))
        for offset,label,value in ((14,'capacity',447),(17,'tired',2),(18,'buffer',2),(20,'wide',2)):
            restore(cold_mem,cold_image);mem[FIELD:FIELD+4]=b'\\xa5'*4
            n=2 if label=='capacity' else 1;mem[JOB+offset:JOB+offset+n]=value.to_bytes(n,'little')
            ok,c=call('PO_NativeFightPrepare_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
            assert not ok and not bus.stores and mem[FIELD:FIELD+4]==b'\\xa5'*4
            fault_cases.append(dict(phase='invalid-job-'+label,event='reject-before-write'))
'''+old)
    old='    for path,digest in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_fight_prepare_guard_faults.py')\n"+old)
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
