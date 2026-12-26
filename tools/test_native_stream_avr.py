#!/usr/bin/env python3
"""Execute full native streaming against canonical rows and separate C commands."""
from pathlib import Path
from test_native_fight_prepare_bus import variant as previous_variant

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous_variant(source)
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    source=source.replace('PO_NativeFightPrepare_Run','PO_NativeFightStream_Run')
    source=source.replace('PO_NativeFightPlan_Stage','PO_NativeDirectCommands_Begin')
    source=source.replace('PO_NativeFightPlan_Consume','PO_NativeDirectCommands_Finish')
    replace('INDEX,JOB=0x6a0,0x7d0','INDEX,JOB,CACHEWORK=0x6a0,0x7d0,0x200')
    replace('spans=((INDEX,22)', 'spans=((CACHEWORK,448),(INDEX,22)')
    old='22:WORK&255,23:WORK>>8,20:RECORDS&255'
    assert source.count(old)==2;source=source.replace(old,'22:CACHEWORK&255,23:CACHEWORK>>8,20:RECORDS&255')
    source=source.replace('foreground_stores=[]','foreground_stores=[];semantic_rows=[]')
    source=source.replace('before_consume,foreground_stores,bus_traffic','before_consume,foreground_stores,bus_traffic,semantic_rows')
    source=source.replace('nonlocal before_consume,foreground_stores\n','nonlocal before_consume,foreground_stores,semantic_rows\n')
    replace("            for label in ('PO_NativeForegroundRows_Fill'", '''            if pc==symbols['PO_NativeFightStream_VisitAsm'] and registers[20]:
                at=registers[18]|registers[19]<<8
                semantic_rows.append(bytes(memory[at:at+2])+bytes(memory[at+4:at+11]))
            for label in ('PO_NativeForegroundRows_Fill\'''')
    replace("            if pc==symbols['PO_NativeDirectCommands_Finish']:\n                assert bus.port",
            "            if pc==symbols['PO_NativeDirectCommands_Begin']:\n                assert bus.port")
    replace('            assert staged_image[stage_at:stage_at+1296]==expected',
            "            assert b''.join(semantic_rows)==expected\n            assert mem[COMMANDS+46]==args.capacity")
    replace("(len(fault)==4 or 'PO_NativeDirectCommands_Finish' in markers)",
        "(len(fault)==4 or ('PO_NativeDirectCommands_Finish' if fault[4]=='finish' else 'PO_NativeDirectCommands_Begin') in markers)")
    start=source.index('        regions=((\'foreground-read\'');end=source.index("        print('PASS native prepare faults'",start)
    source=source[:start]+'''        tags=int.from_bytes(cold_mem[CACHE+8:CACHE+12],'little')
        regions=(('foreground-read','read',31232,31232+512,None),
                 ('foreground-write','write',pose,pose+432,None),
                 ('cache-begin-read','read',tags,tags+288,'stream'),
                 ('stream-read','read',pose,pose+432,'stream'),
                 ('stream-write','write',cold_command,cold_command+1520,'stream'),
                 ('finish-read','read',cold_command,cold_command+1520,'finish'),
                 ('finish-write','write',cold_command,cold_command+1520,'finish'))
        for label,kind,lo,hi,phase in regions:
            for event in ('epoch','close'):
                restore(cold_mem,cold_image);mem[FIELD:FIELD+4]=b'\\xa5'*4
                fault=(kind,lo,hi,event,phase) if phase else (kind,lo,hi,event)
                fault_seen=False
                ok,c=call('PO_NativeFightStream_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
                assert fault_seen and not ok and mem[FIELD:FIELD+4]==b'\\xa5'*4,(label,event)
                assert mem[PLAN+8]==0 and mem[COMMANDS+46]==args.capacity,(label,event,'readiness/capacity')
                fault_cases.append(dict(phase=label,event=event));fault=None
''' +source[end:]
    replace('real_staging_and_compact_consume=True,','real_staging_and_compact_consume=False,streaming_without_compact_plan=True,')
    replace('    for path,digest in bindings.items():assert',
        "    bind(ROOT/'tools/test_native_stream_avr.py')\n    for path,digest in bindings.items():assert")
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
