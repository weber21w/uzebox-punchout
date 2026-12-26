#!/usr/bin/env python3
"""Run paired-cache preparation/publication with the actual hybrid ISR."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    base=ROOT/'tools/test_native_record_describe_video.py';source=base.read_text()
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("p.add_argument('--output',type=Path,required=True)", "p.add_argument('--output',type=Path,required=True)\n    p.add_argument('--poses',type=Path,default=ROOT/'build/native-source-cache-allocated-v57')")
    replace("    count,height=struct.unpack_from('<HB',image,32778)", "    pose_image=bind(a.poses/f'fight-{match:02}.bin')\n    count,height=struct.unpack_from('<HB',pose_image,32778)")
    replace("base=struct.unpack_from('<I',image,32800)", "base=struct.unpack_from('<I',pose_image,32800)")
    replace("top=image[32781]+image[32782]", "top=pose_image[32781]+pose_image[32782]")
    replace("struct.unpack_from('<HH',image,33088+i*4)", "struct.unpack_from('<HH',pose_image,33088+i*4)")
    replace("program=image[base+at:base+at+(token&511)]", "program=pose_image[base+at:base+at+(token&511)]")
    replace("('PunchOutNativeSourceCache.c'", "('PunchOutNativeSourcePair.c','NativeSourcePairBridge.c','NativeSourcePairIsCurrent.s'")
    replace("'PunchOutNativeDirectCommands.c','PunchOutNativeDirectRaster.c','PlayableNativeDirectCommands.c'", "'NativePairCommands.c','PunchOutNativeDirectRaster.c','PlayableNativePairCommands.c'")
    replace("'NativeDirectCommandPush.s'", "'NativePairCommandPush.s'")
    replace("'NativeDirectCommandPushABI.c'", "'NativePairCommandPushABI.c'")
    replace("if path.name=='PunchOutNativeDirectCommands.c'", "if path.name=='NativePairCommands.c'")
    replace("    _,native_symbols", "    _,native_symbols") if "    _,native_symbols" in source else None
    replace("    program,symbols=loaded['hybrid']", "    program,symbols=loaded['hybrid'];symbols['po_native_source_front']=0x800589")
    replace("('po_command_front','po_native_initial_trim','po_native_erase_gap')", "('po_command_front','po_native_initial_trim','po_native_erase_gap','po_native_source_front')")
    replace("    put('po_epoch',77);put('po_native_prepare_open',1)", "    put('po_epoch',77);put('po_native_prepare_open',1);put('po_native_source_front',1)\n    put('po_command_front',layout['fixed_addresses']['command_back']&65535,2)")
    replace("for fault in ('closed','epoch'):", "for fault in ('closed','epoch','owner'):")
    replace("            else:put('po_epoch',(saved_epoch+1)&255)", "            elif fault=='epoch':put('po_epoch',(saved_epoch+1)&255)\n            else:put('po_native_source_front',before_front[5]^1)")
    replace("rejected_publications+=1;put('po_native_prepare_open',1);put('po_epoch',saved_epoch)", "rejected_publications+=1;put('po_native_prepare_open',1);put('po_epoch',saved_epoch);put('po_native_source_front',before_front[5])")
    source=source.replace('0x584:0x589','0x584:0x58a').replace('range(0x584,0x589)','range(0x584,0x58a)').replace('range(0x680,0x694)','range(0x680,0x6aa)')
    replace("roots=['PO_NativeDirectRecords_Init'", "roots=['PO_NativeSourcePair_IsCurrent','PO_NativeSourcePair_IsCurrentReference',*['PO_NativeSourcePair_'+n for n in ('Begin','Probe','Seal','Get','Ready')],'PO_NativeDirectRecords_Init'")
    replace("    zero_id=records.index(bytes(22));cases=[];minimum_gap=999999;rejected_publications=0", """    zero_id=records.index(bytes(22));cases=[];minimum_gap=999999;rejected_publications=0;wrong_buffers=0;cold_fill_cases=0;live_fields=[]
    def front_sources():
        owner=mem[addr('po_native_source_front')];pair=layout['native_source_pair']
        p,t=pair['pixels'][owner],pair['tags'][owner]
        command=layout['fixed_addresses']['command_back' if owner else 'command_front']
        return bytes(bus.image[p:p+3168]+bus.image[t:t+288]+bus.image[command:command+1520]+bus.image[pair['dirty'][owner]:pair['dirty'][owner]+1])""")
    replace("        before_front=bytes(mem[0x584:0x58a]);clocks=0;stores=len(bus.stores)", """        before_front=bytes(mem[0x584:0x58a]);before_sources=front_sources();clocks=0;stores=len(bus.stores)
        assert not call('PO_NativeDirectCommands_Begin',{24:0x40,25:7,22:mem[addr('po_native_source_front')],20:start,18:wide})[0]
        assert len(bus.stores)==stores and front_sources()==before_sources and bytes(mem[0x584:0x58a])==before_front
        wrong_buffers+=1""")
    replace("        assert bytes(mem[0x584:0x58a])==before_front", "        assert bytes(mem[0x584:0x58a])==before_front and front_sources()==before_sources")
    replace("        assert mem[0x5f]==0x80 and not mem[addr('po_native_prepare_open')]", "        assert mem[0x5f]==0x80 and not mem[addr('po_native_prepare_open')] and mem[addr('po_native_source_front')]==buffer")
    source=source.replace("layout['native_source_cache']['pixels']", "layout['native_source_pair']['pixels'][buffer]")
    replace("        case['hidden_seed_complete_source']=True", "        case['hidden_seed_complete_source']=True;case['paired_source_slot']=buffer;case['old_front_sources_unchanged']=True\n        live_fields.append((initial,bytes(bus.image),buffer))")
    replace("if at==0x4e and bus.pending_store is not None:injection('write')", """if at==0x4e and bus.pending_store is not None:
                injection('write')
                private=layout['native_source_pair']['pixels'][mem[addr('po_native_source_front')]^1]
                if private<=bus.pending_store[0]<private+3168:injection('pixel')""")
    replace("for mode in ('epoch','close'):", "for mode in ('epoch','close','owner'):")
    replace("                else:put('po_native_prepare_open',0)", "                elif fault[1]=='owner':put('po_native_source_front',0)\n                else:put('po_native_prepare_open',0)")
    # Capture successful old fronts for both owners; fail after the first
    # real pixel write and replay the complete old ISR before/after failure.
    marker="    # Isolate coordinator behavior against the compiled C reference."
    assert source.count(marker)==1
    extra='''    old_front_replays=[]
    for owner in (0,1):
        seed,seed_image,_=next(v for v in reversed(live_fields) if v[2]==owner)
        mem[:]=seed;bus=CacheSPI(bytearray(seed_image),mem);put('po_native_prepare_open',1)
        saved_sources=front_sources();saved_meta=bytes(mem[0x584:0x588]);saved_owner=mem[addr('po_native_source_front')]
        assert call('PO_NativeDirectCommands_Begin',{24:0x40,25:7,22:owner^1,20:48,18:0})[0]
        for y in range(144):
            mem[0x700:0x70b]=struct.pack('<IHHBBB',500+y,blank,blank,143,88,88)
            assert call('PO_NativeDirectCommands_Push',{24:0x40,25:7,22:0,23:7})[0]
        fault=('pixel','epoch',False);fault_seen=0
        assert not call('PO_NativeDirectCommands_Finish',{24:0x40,25:7,22:0x10,23:7})[0]
        assert fault_seen and not call('PO_NativeDirectCommands_Publish',{24:0x40,25:7})[0]
        fault=None
        assert front_sources()==saved_sources and bytes(mem[0x584:0x588])==saved_meta and mem[addr('po_native_source_front')]==saved_owner
        peer=owner^1;assert bus.image[layout['native_source_pair']['dirty'][peer]]==1
        failed_image=bytes(bus.image)
        put('po_native_prepare_open',1)
        assert call('PO_NativeDirectRecords_Init',{24:0x40,25:6,22:match})[0]
        assert call('PO_NativeSourcePair_Begin',{24:0x80,25:6})[0]
        assert mem[addr('po_lines'):addr('po_lines')+288]==bytes((255,))*288
        mem[0x710:0x714]=bytes((165,))*4
        assert call('PO_NativeSourcePair_Probe',{24:0x80,25:6,20:244,21:1,22:0,23:0,18:0x10,19:7})[0]==1
        assert mem[0x710:0x714]==bytes((165,))*4
        assert call('PO_NativeSourcePair_Seal',{24:0x80,25:6})[0]
        assert call('PO_NativeSourcePair_Get',{24:0x80,25:6,20:244,21:1,22:0,23:0,18:0x10,19:7})[0]
        physical=int.from_bytes(mem[0x710:0x714],'little')
        assert bus.image[physical:physical+22]==records[500]
        assert call('PO_NativeSourcePair_Ready',{24:0x80,25:6})[0]
        assert bus.image[layout['native_source_pair']['dirty'][peer]]==0
        assert front_sources()==saved_sources and not call('PO_NativeDirectCommands_Publish',{24:0x40,25:7})[0]
        recovered_image=bytes(bus.image);replays=[]
        for contents in (seed_image,failed_image,recovered_image):
            mm=bytearray(seed);spi=CacheSPI(bytearray(contents),mm);video=[];sync=[];audio=[]
            def output(at,value,cycle):
                spi.write(at,value,cycle)
                if at==0x28:video.append((cycle,value))
                if at==0x25:sync.append((cycle,value&1))
            def instruction(pc,cycle,r,m):
                opcode,args,_,_=program[pc]
                if opcode=='sts' and int(args[0],0)==0xb3:audio.append((cycle+2,r[int(args[1][1:])]))
            _,c,_,_,_=run(program,symbols['sub_video_realtime'],mm,0,mm[addr('po_epoch')],addr('po_lines'),addr('po_epoch'),
                registers={i:0 for i in range(32)},preserved_registers=(),flash=flash,hardware_stack=True,
                io_read=spi.read,io_write=output,instruction_hook=instruction,max_steps=600000)
            replays.append((c,video,sync,audio))
        assert replays[0]==replays[1]==replays[2]
        old_front_replays.append(dict(owner=owner,cycles=replays[0][0],pixels=len(replays[0][1]),actual_partial_pixel_write=True,
            old_front_video_sync_audio_unchanged=True,failed_preparation_unpublished=True,dirty_recovery_verified=True,recovery_unpublished=True))
        print('PASS old front after private pixel failure',old_front_replays[-1],flush=True)
'''
    source=source.replace(marker,extra+marker)
    replace("        if trial%47==0:mem[0x690]=78", "        if trial%47==0:mem[0x690]=78\n        if trial%53==0:put('po_native_source_front',0)")
    replace("            bus=CacheSPI(bytearray(u_image),mem);put('po_epoch',77);put('po_native_prepare_open',1)", "            bus=CacheSPI(bytearray(u_image),mem);put('po_epoch',77);put('po_native_prepare_open',1);put('po_native_source_front',1)")
    replace("            u_records=[restore(u_packet,i) for i in range(u_layout['packed_records']['records'])];u_zero=u_records.index(bytes(22))", """            u_records=[restore(u_packet,i) for i in range(u_layout['packed_records']['records'])];u_zero=u_records.index(bytes(22))
            for live_owner in (0,1):
                bus=CacheSPI(bytearray(u_image),mem);put('po_epoch',77);put('po_native_prepare_open',1);put('po_native_source_front',live_owner)
                assert call('PO_NativeDirectRecords_Init',{24:0x40,25:6,22:u_match})[0]
                assert call('PO_NativeSourceCache_Init',{24:0x80,25:6,22:work&255,23:work>>8,20:0x40,21:6})[0]
                before=bytes(bus.image);count=len(bus.stores);pair=u_layout['native_source_pair'];peer=live_owner^1
                assert call('PO_NativeSourcePair_Begin',{24:0x80,25:6})[0]
                assert call('PO_NativeSourcePair_Seal',{24:0x80,25:6})[0]
                assert call('PO_NativeSourcePair_Get',{24:0x80,25:6,20:244,21:1,22:0,23:0,18:0x10,19:7})[0]
                physical=int.from_bytes(mem[0x710:0x714],'little')
                assert pair['pixels'][peer]<=physical<pair['pixels'][peer]+3168 and bus.image[physical:physical+22]==u_records[500]
                assert call('PO_NativeSourcePair_Ready',{24:0x80,25:6})[0]
                allowed=set(range(pair['pixels'][peer],pair['pixels'][peer]+3168))|set(range(pair['tags'][peer],pair['tags'][peer]+288))|{pair['dirty'][peer]}
                assert len(bus.stores)-count==312 and all(at in allowed for at,value in bus.stores[count:])
                assert all(a==b or i in allowed for i,(a,b) in enumerate(zip(before,bus.image)))
                assert bus.image[pair['dirty'][peer]]==0 and mem[addr('po_native_source_front')]==live_owner
                cold_fill_cases+=1""")
    replace("    bus=CacheSPI(bytearray(image),mem);put('po_epoch',77);put('po_native_prepare_open',1)", "    bus=CacheSPI(bytearray(image),mem);put('po_epoch',77);put('po_native_prepare_open',1);put('po_native_source_front',1)\n    put('po_command_front',layout['fixed_addresses']['command_back']&65535,2)")
    replace("    deadline=None\n    for path in (*sources", """    deadline=None
    malformed_pairs=0
    descriptor=31232+48;pair_info=layout['native_source_pair']
    corruptions=((0,b'BAD!'),(4,b'\\0'),(5,b'\\0'),(6,b'\\0'),(7,b'\\0'),
        (14,pair_info['pixels'][0].to_bytes(3,'little')),(17,pair_info['tags'][0].to_bytes(3,'little')),
        (20,b'\\0\\0\\0'),(23,b'\\0\\0\\0'),(26,b'\\2'),(27,b'\\1'),
        (14,(65530).to_bytes(3,'little')),(17,(65530).to_bytes(3,'little')),
        (14,layout['foreground_index']['address'].to_bytes(3,'little')),
        (17,layout['native_row_lookup']['segments'][0]['address'].to_bytes(3,'little')))
    for offset,data in corruptions:
        invalid=bytearray(image);invalid[descriptor+offset:descriptor+offset+len(data)]=data
        bus=CacheSPI(invalid,mem);put('po_epoch',77);put('po_native_prepare_open',1);put('po_native_source_front',1)
        assert call('PO_NativeDirectRecords_Init',{24:0x40,25:6,22:match})[0]
        mem[0x680:0x6aa]=bytes((165,))*42;before=bytes(bus.image);count=len(bus.stores)
        assert not call('PO_NativeSourceCache_Init',{24:0x80,25:6,22:addr('po_lines')&255,23:addr('po_lines')>>8,20:0x40,21:6})[0]
        assert mem[0x680:0x6aa]==bytes((165,))*42 and bytes(bus.image)==before and len(bus.stores)==count
        malformed_pairs+=1
    for path in (*sources""")
    replace("        full_target_flash_and_SRAM_fit_verified=False", "        paired_cache=True,paired_cold_fill_cases=cold_fill_cases,old_front_failure_replays=old_front_replays,cache_state_bytes=42,assembly_owner_check=True,wrong_front_buffer_rejections=wrong_buffers,atomic_command_cache_publication=True,malformed_pair_rejections=malformed_pairs,\n        full_target_flash_and_SRAM_fit_verified=False")
    replace("for path,digest in bindings.items():assert", "for path in (ROOT/'tools/test_native_source_pair_video.py',ROOT/'tools/test_native_record_describe_video.py',ROOT/'src/PunchOutNativeSourcePair.h'):bind(path)\n    for path,digest in bindings.items():assert")
    replace("print('PASS assembly-coordinated hybrid field',case,flush=True)", "print('PASS paired hybrid field',scenario,clocks,flush=True)")
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))

if __name__=='__main__':main()
