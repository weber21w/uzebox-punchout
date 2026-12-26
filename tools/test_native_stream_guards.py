#!/usr/bin/env python3
"""Exercise native stream arena/descriptor rejection and segmented packets."""
from pathlib import Path
from test_native_stream_avr import variant as stream_variant

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=stream_variant(source)
    old="        print('PASS native prepare faults',len(fault_cases),flush=True)"
    assert source.count(old)==1
    source=source.replace(old,'''        for label,target in (('later-segment-pose',pose),('later-segment-snapshot',layout['native_foreground_cache']['tail_address'])):
            restore(cold_mem,cold_image);mem[FIELD:FIELD+4]=b'\\xa5'*4
            original=int.from_bytes(bus.image[31232+447:31232+450],'little')
            raw=bytearray(43);raw[:4]=b'PT52';struct.pack_into('<HBB',raw,4,44,2,match)
            struct.pack_into('<H',raw,8,0);raw[10:13]=original.to_bytes(3,'little');struct.pack_into('<H',raw,13,43)
            struct.pack_into('<H',raw,15,22);raw[17:20]=target.to_bytes(3,'little');struct.pack_into('<H',raw,20,22)
            bus.image[31232+437:31232+480]=raw
            ok,c=call('PO_NativeFightStream_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
            assert not ok and mem[INDEX+21]==1 and not bus.stores
            assert mem[FIELD:FIELD+4]==b'\\xa5'*4 and mem[PLAN+8]==0
            fault_cases.append(dict(phase=label,event='format-reject-before-write'))
        def invalid(label,patch_at=None,value=0,n=2,to=FIELD,job_at=JOB):
            restore(cold_mem,cold_image)
            if patch_at is not None:mem[patch_at:patch_at+n]=value.to_bytes(n,'little')
            before=bytes(mem)
            ok,c=call('PO_NativeFightStream_Run',{24:job_at&255,25:job_at>>8,22:to&255,23:to>>8})
            assert not ok and not bus.stores and not bus.reads,(label,'SPI before reject')
            assert all(mem[at:at+length]==before[at:at+length] for at,length in spans),(label,'mutated input')
            fault_cases.append(dict(phase=label,event='atomic-reject-before-SPI'))
        invalid('null-job',job_at=0);invalid('null-output',to=0)
        for offset in (0,2,4,6,8,10,12):invalid('null-job-pointer-'+str(offset),JOB+offset)
        for at,label in ((COMMANDS,'cache'),(COMMANDS+2,'batch'),(CACHE+2,'hash'),
                         (CACHE,'records'),(SOURCE,'OAM'),(READER,'reader-cache')):
            invalid('null-'+label,at)
        for offset,label,value,n in ((14,'capacity',447,2),(17,'tired',2,1),(18,'buffer',2,1),(20,'wide',2,1)):
            invalid('invalid-job-'+label,JOB+offset,value,n)
        for value in (0,9,11,251,255):invalid('invalid-command-capacity-'+str(value),COMMANDS+46,value,1)
        for delta in (-447,-1,0,1,447):
            invalid('hash-row-overlap-'+str(delta),CACHE+2,WORK+delta)
            invalid('row-hash-overlap-'+str(delta),JOB+12,CACHEWORK+delta)
        objects=(JOB,FIELD,PLAN,COMMANDS,CACHE,RECORDS,INDEX,FOREGROUND,READER,SOURCE,OAM,BATCH)
        for at in objects:
            if at!=FIELD:invalid('output-alias-'+str(at),to=at)
            if at!=BATCH:invalid('batch-alias-'+str(at),COMMANDS+2,at)
            invalid('reader-cache-alias-'+str(at),READER,at)
        for at in (WORK,WORK+431,WORK+432,CACHEWORK,CACHEWORK+447):
            invalid('batch-arena-alias-'+str(at),COMMANDS+2,at)
        for at in (WORK,WORK+431,CACHEWORK,CACHEWORK+447):
            invalid('reader-cache-arena-alias-'+str(at),READER,at)
'''+old)
    old='    for path,digest in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_stream_guards.py')\n"+old)
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
