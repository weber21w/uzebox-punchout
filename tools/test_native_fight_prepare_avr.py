#!/usr/bin/env python3
"""Execute native FG Fill through final commands; profile the complete pass."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('import struct\n','import struct\nimport subprocess\nfrom collections import Counter\nfrom avr_tools import tool\n')
    replace('ROOT=Path(__file__).resolve().parents[1]', 'ROOT=Path(__file__).resolve().parents[1]\nINDEX,JOB=0x6a0,0x7d0')
    old="    assert 'PO_NativeDirectCommands_Publish' not in symbols"
    replace(old,old+'''
    candidate=(program,symbols,flash)
    cc='gcc16' if '16.1' in build['compiler'] else 'avr'
    reference_folder=ROOT/f'build/native-fight-plan-{cc}-v88'
    report(reference_folder/'validation.json')
    ref_program,ref_symbols=load(reference_folder/'rows.elf');bind(reference_folder/'rows.elf')
    ref_flash=bind(reference_folder/'rows.bin').ljust(65536,b'\\0')
    reference_target=(ref_program,ref_symbols,ref_flash)
    ref_start,ref_end,ref_bss=(ref_symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'))
    owners={}
    for line in subprocess.check_output([tool('avr-nm'),'-S',str(args.prepared/'rows.elf')],text=True).splitlines():
        row=line.split()
        if len(row)==4 and row[2] in ('t','T'):
            at,n=int(row[0],16),int(row[1],16)
            for pc in range(at,at+n,2):owners[pc]=row[3]
    # These unchanged assembly routines omit ELF .size. Their linear source
    # bodies end at the first RET (loops/branches stay inside that span).
    for entry,label in (('SpiRamReadInto','kernel_SpiRamReadInto'),
                        ('spiram_address','kernel_SPI_address_helpers'),
                        ('PO_NativeSourceWrite22','PO_NativeSourceWrite')):
        pc=symbols[entry]
        while True:
            op,operands,width,target=program[pc];owners[pc]=label
            if op=='ret':break
            pc+=width
    markers={};profile=Counter();before_consume=None;foreground_stores=[]
''')
    replace('spans=((READER,28)', 'spans=((INDEX,22),(JOB,21),(READER,28)')
    replace('        nonlocal clock,maximum_stack,fault_seen',
        '        nonlocal clock,maximum_stack,fault_seen,markers,profile,before_consume,foreground_stores')
    replace('        _,clocks,_,writes,reads=run(', '''        last=[None,0]
        if name=='PO_NativeFightPrepare_Run':
            markers={};profile=Counter();before_consume=None;foreground_stores=[]
        store_start=len(bus.stores)
        def measure(pc,cycle,registers,memory):
            nonlocal before_consume,foreground_stores
            if name!='PO_NativeFightPrepare_Run':return
            if last[0] is not None:profile[owners.get(last[0],'unattributed_assembly')]+=cycle-last[1]
            last[:]=[pc,cycle]
            for label in ('PO_NativeForegroundRows_Fill','PO_NativeFieldBatch_Begin',
                          'PO_NativeFightPlan_Stage','PO_NativeFightPlan_Consume'):
                if pc==symbols[label]:markers[label]=cycle
            if pc==symbols['PO_NativeFieldBatch_Begin']:
                foreground_stores=list(bus.stores[store_start:])
            if pc==symbols['PO_NativeFightPlan_Consume']:
                assert bus.port&16 and bus.pending is None and bus.pending_store is None
                before_consume=(bytes(memory),bytes(bus.image))
        _,clocks,_,writes,reads=run(''')
    replace('max_steps=20000000,io_read=read,io_write=write)',
        'max_steps=20000000,io_read=read,io_write=write,instruction_hook=measure)')
    replace('        clock+=clocks+32', '''        if name=='PO_NativeFightPrepare_Run':
            profile[owners.get(last[0],'unattributed_assembly')]+=clocks-last[1]
            assert sum(profile.values())==clocks
        clock+=clocks+32''')
    replace("            if fault and not fault_seen and kind==fault[0] and fault[1]<=at<fault[2]:",
        "            if fault and not fault_seen and kind==fault[0] and fault[1]<=at<fault[2] and (len(fault)==4 or 'PO_NativeFightPlan_Consume' in markers):")
    replace('allowed=set(range(0x20,0x60))|set(range(start,bss))|set(range(0xf00,4352))',
        'allowed=set(range(0x20,0x60))|set(range(start,bss))|set(range(ref_start,ref_bss))|set(range(0xf00,4352))')
    replace('pose=int.from_bytes(image[31255:31258],\'little\');image[pose:pose+432]=bytes(fg)',
        "pose=int.from_bytes(image[31255:31258],'little')\n        layout=json.loads(bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.json'))")
    replace("mem[FOREGROUND:FOREGROUND+6]=struct.pack('<IBB',pose,77,1)",
        "mem[FOREGROUND:FOREGROUND+6]=bytes(6)")
    replace('        for warm in (False,True):', '''        assert call('PO_NativeForegroundFixed_Init',{24:INDEX&255,25:INDEX>>8,22:match})[0]
        for warm in (False,True):''')
    begin=source.index('            begin=mapper(case);assert plan_init(buffer)[0]')
    end=source.index('            candidate_image=bytes(bus.image);',begin)
    source=source[:begin]+'''            mem[JOB:JOB+21]=struct.pack('<8H5B',PLAN,COMMANDS,INDEX,FOREGROUND,READER,SOURCE,WORK,448,
                case['top'],case['tired'],buffer,64 if wide else 48,wide)
            before_source=bytes(mem[SOURCE:SOURCE+8]);before_oam=bytes(mem[OAM:OAM+256])
            mem[FIELD:FIELD+4]=b'\\xa5'*4
            if not warm:cold_mem,cold_image=bytes(mem),bytes(bus.image)
            ok,prepare_clocks=call('PO_NativeFightPrepare_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
            assert ok,(match,tired,warm,'Prepare',mem[PLAN:PLAN+13].hex(),mem[INDEX:INDEX+22].hex())
            assert len(markers)==4 and before_consume is not None
            fill_at=markers['PO_NativeForegroundRows_Fill'];mapper_at=markers['PO_NativeFieldBatch_Begin']
            stage_at_clock=markers['PO_NativeFightPlan_Stage'];consume_at=markers['PO_NativeFightPlan_Consume']
            begin=stage_at_clock-mapper_at;stage_clocks=consume_at-stage_at_clock;consume_clocks=prepare_clocks-consume_at
            foreground_clocks=mapper_at-fill_at;entry_clocks=fill_at
            assert prepare_clocks==entry_clocks+foreground_clocks+begin+stage_clocks+consume_clocks
            command=65536+int.from_bytes(mem[PLAN+4:PLAN+6],'little');stage_at=command+224
            staged_mem,staged_image=before_consume
            assert staged_image[stage_at:stage_at+1296]==expected
            assert bytes(bus.image[pose:pose+432])==bytes(fg)
            assert mem[FOREGROUND:FOREGROUND+6]==struct.pack('<IBB',pose,77,1)
            assert mem[INDEX+21]==0 and mem[READER+26]==0
            assert mem[PLAN+8]==2 and mem[COMMANDS+43]==2 and mem[CACHE+18]==4
            assert mem[SOURCE:SOURCE+8]==before_source and mem[OAM:OAM+256]==before_oam
            allowed_fg=set(range(pose,pose+432))|set(range(31232+88,31232+288))|{31232+86}
            tail=layout['native_foreground_cache']['tail_address'];allowed_fg|=set(range(tail,tail+49))
            assert all(at in allowed_fg for at,value in foreground_stores)
            assert len(foreground_stores)==(0 if warm else 683)
            assert mem[BATCH+args.capacity:BATCH+250]==b'\\xa5'*(250-args.capacity)
''' +source[end:]
    replace("            restore(staged_mem,staged_image)\n            assert call('PO_NativeDirectCommands_Begin'", '''            program,symbols,flash=reference_target
            restore(staged_mem,staged_image);mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
            mem[ref_start:ref_bss]=bytes(ref_bss-ref_start)
            if ref_end>ref_start:
                at=symbols['__data_load_start'];mem[ref_start:ref_end]=flash[at:at+ref_end-ref_start]
            put('po_epoch',77);put('po_native_prepare_open',1);put('po_opponent',match)
            call('PO_TableReset',{})
            assert call('PO_NativeDirectRecords_Init',{24:RECORDS&255,25:RECORDS>>8,22:match})[0]
            assert call('PO_NativeSourceCache_Init',{24:CACHE&255,25:CACHE>>8,22:WORK&255,23:WORK>>8,20:RECORDS&255,21:RECORDS>>8})[0]
            assert call('PO_NativeDirectCommands_Init',{24:COMMANDS&255,25:COMMANDS>>8,22:CACHE&255,23:CACHE>>8,
                20:blank&255,21:blank>>8,18:BATCH&255,19:BATCH>>8,16:args.capacity})[0]
            assert call('PO_NativeDirectCommands_Begin\'''')
    replace('                consume_clocks=consume_clocks,command_sha256=',
        '                consume_clocks=consume_clocks,prepare_clocks=prepare_clocks,entry_clocks=entry_clocks,foreground_clocks=foreground_clocks,foreground_table_writes=len(foreground_stores),instruction_profile=dict(profile),command_sha256=')
    replace('            restore(candidate_mem,candidate_image)',
        '            program,symbols,flash=candidate\n            restore(candidate_mem,candidate_image)')
    replace("            print('PASS plan',match,tired,'warm',warm,'clocks',begin,stage_clocks,consume_clocks,flush=True)",
        "            print('PASS native prepare',match,tired,'warm',warm,'clocks',prepare_clocks,'FG',foreground_clocks,'writes',len(foreground_stores),flush=True)")
    begin=source.index('    if args.faults:\n')
    end=source.index('    for path in (Path(__file__)',begin)
    source=source[:begin]+'''    if args.faults:
        cold_buffer=cold_mem[JOB+18]
        cmd_offset=COMMANDS+4+cold_buffer*2
        cold_command=65536+int.from_bytes(cold_mem[cmd_offset:cmd_offset+2],'little')
        regions=(('foreground-read','read',31232,31232+512),
                 ('foreground-write','write',pose,pose+432),
                 ('stage-read','read',pose,pose+432),
                 ('stage-write','write',cold_command+224,cold_command+1520),
                 ('consume-read','read',cold_command+224,cold_command+1520),
                 ('consume-write','write',cold_command,cold_command+1520))
        for label,kind,lo,hi in regions:
            for event in ('epoch','close'):
                restore(cold_mem,cold_image);mem[FIELD:FIELD+4]=b'\\xa5'*4
                fault=(kind,lo,hi,event,'consume') if label.startswith('consume-') else (kind,lo,hi,event)
                fault_seen=False
                ok,c=call('PO_NativeFightPrepare_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
                assert fault_seen and not ok and mem[FIELD:FIELD+4]==b'\\xa5'*4,(label,event)
                assert mem[PLAN+8]==0,(label,event,'stale plan readiness')
                fault_cases.append(dict(phase=label,event=event));fault=None
        print('PASS native prepare faults',len(fault_cases),flush=True)
''' +source[end:]
    replace('    for path,digest in bindings.items():assert',
        "    bind(ROOT/'tools/test_native_fight_prepare_avr.py')\n    for path,digest in bindings.items():assert")
    replace('foreground_table_supplied_by_oracle=True,native_frontend_integrated=False,',
        'foreground_table_supplied_by_oracle=False,native_foreground_Fill_executed=True,native_exact_input_foreground_cache_hits=True,complete_preparation_instruction_profile=True,native_frontend_integrated=False,')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
