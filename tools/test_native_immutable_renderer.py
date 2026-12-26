#!/usr/bin/env python3
"""Execute live PN54 FG/mapper/glyph/NR54/commands; compare original-C fields."""
import argparse,bisect,ctypes as C,hashlib,json,random,struct,subprocess
from collections import Counter
from pathlib import Path
from avr_tools import tool
from build_native_tile_storage import shadow_addresses
from capture_native_display import unpack
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]
FGROWS,READER,SOURCE,INDEX,CATALOG=0x200,0x640,0x680,0x6a0,0x6c0
COMMANDS,STREAM,FG,FIELD,JOB,BATCH,OAM,WORK=0x740,0x780,0x7a0,0x7c0,0x7d0,0x800,0x900,0xa20
SPANS=((FGROWS,432),(READER,28),(SOURCE,8),(INDEX,22),(CATALOG,50),(COMMANDS,50),(STREAM,26),(FG,4),(FIELD,4),(JOB,21),(BATCH,250),(OAM,256),(WORK,448))
def main():
    p=argparse.ArgumentParser();p.add_argument('--prepared',type=Path,required=True);p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--matches',type=int,nargs='+',default=list(range(14)));p.add_argument('--colors',type=int,nargs='+',default=[0,1]);p.add_argument('--buffers',type=int,nargs='+',default=[0,1]);p.add_argument('--wide',type=int,nargs='+',default=[0,1]);p.add_argument('--faults',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path),actual)==actual,path;bindings[str(path)]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for path,h in value['source_bindings'].items():bind(path,h)
        return value
    build=report(a.prepared/'validation.json');allocation=report(a.layouts/'validation.json');assert build['all_eight_calibrated_graphics_sections_exact'] and allocation['image_ABI']=='PN54'
    fixtures=[]
    for family in ('roster','referee'):
        folder=ROOT/f'build/native-field-reuse-{family}-gcc16-v109';prior=report(folder/'validation.json');seen=set()
        for case in prior['fields_tested']:
            key=case['match'],case['snapshot_file'],case['snapshot'],case['tired']
            if key in seen:continue
            seen.add(key)
            if case['match'] in a.matches and case['tired'] in a.colors:fixtures.append((family,case,bind(folder/f'c{len(seen)-1:02}.rows')))
    configs=json.loads(bind(ROOT/'build/native-referee-fight-rows-host-v76/fixtures.json'))+json.loads(bind(ROOT/'build/native-referee-all-displays-host-v76/fixtures.json'))
    host_path=ROOT/'build/native-referee-fight-rows-host-v76/fight.so';bind(host_path);host=C.CDLL(str(host_path));ptr=C.POINTER(C.c_ubyte)
    host.start.argtypes=[ptr,C.c_ubyte,ptr];host.start.restype=C.c_ubyte;host.foreground_frame.argtypes=[ptr,*([C.c_ubyte]*5),ptr];host.foreground_frame.restype=C.c_ubyte
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)
    elf=a.prepared/'renderer.elf';program,symbols=load(elf);bind(elf);flash=bind(a.prepared/'renderer.bin').ljust(65536,b'\0');assert len(flash)==65536
    ranges=[]
    for line in subprocess.check_output([tool('avr-nm'),'-S',str(elf)],text=True).splitlines():
        words=line.split()
        if len(words)==4 and words[2] in ('T','t') and int(words[1],16):ranges.append((int(words[0],16),int(words[1],16),words[3]))
    ranges.sort();starts=[r[0] for r in ranges]
    def label(pc):
        i=bisect.bisect_right(starts,pc)-1
        return ranges[i][2] if i>=0 and pc<ranges[i][0]+ranges[i][1] else 'unattributed_assembly'
    ds,de,bss=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'));assert bss<=FGROWS-1
    dispatch_names=('PO_NativeRowLookup_Find','PO_NativeRowExtended_Find','PO_NativeIndependent_Decode','PO_NativeActor_Decode','PO_NativeActor_FindField','PO_NativeGlyph_LineStateExtended','PO_NativeForegroundVector_Find','PO_NativeFieldBatch_LineHigh')
    dispatch_at={symbols[n]:n for n in dispatch_names if n in symbols}
    positions=shadow_addresses();rng=random.Random(0x46911101);mem=bus=clock=None;stages={};observed=[];profile=Counter();dispatch=Counter();peak=0;fault=None;fault_seen=False;fault_counts=Counter();field_cases=[];last=None
    def put(n,v,size=1):at=symbols[n]&65535;mem[at:at+size]=v.to_bytes(size,'little')
    def get(n,size=1):at=symbols[n]&65535;return int.from_bytes(mem[at:at+size],'little')
    def restore(state,image):
        nonlocal mem,bus,clock
        mem=bytearray(state);bus=CacheSPI(bytearray(image),mem);clock=0
    def call(name,args,collect=False):
        nonlocal clock,peak,fault_seen
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};regs.update(args);final={};origin=clock;last_instruction=None;metadata_before=bytes(mem[SOURCE:SOURCE+8])+bytes(mem[OAM:OAM+256])+bytes(mem[JOB:JOB+21]);catalog_before=bytes(mem[CATALOG:CATALOG+50]);field_before=bytes(mem[FIELD:FIELD+4]);last_globals=tuple(get(n,z) for n,z in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1),('po_native_source_front',1)))
        def instruction(pc,t,r,mm):
            nonlocal last_instruction
            if collect:
                if last_instruction is not None:profile[label(last_instruction[0])]+=t-last_instruction[1]
                last_instruction=(pc,t)
                if pc in dispatch_at:dispatch[dispatch_at[pc]]+=1
                for function in ('PO_NativeForegroundSRAM_Fill','PO_NativeFieldBatch_Begin','PO_NativeImmutableCommands_Begin','PO_NativeImmutableCommands_Finish'):
                    if pc==symbols[function]:assert function not in stages;stages[function]=t
                if pc==symbols['PO_NativeImmutableCommands_Push']:
                    at=r[22]|r[23]<<8;observed.append(bytes(mm[at:at+11]))
            if name.endswith('_Publish'):
                current=tuple(get(n,z) for n,z in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1),('po_native_source_front',1)))
                if current!=last_globals:assert not mm[0x5f]&128,('publish outside cli',pc)
        def inject():
            nonlocal fault_seen
            if fault and not fault_seen:
                kind,at,event=fault
                n=len(bus.reads) if kind=='read' else len(bus.stores)
                if n>=at:
                    fault_seen=True
                    if event=='epoch':put('po_epoch',(get('po_epoch')+1)&255)
                    elif event=='close':put('po_native_prepare_open',0)
                    else:put('po_native_source_front',get('po_native_source_front')^1)
        def read(at,t):v=bus.read(at,origin+t);inject();return v
        def write(at,v,t):bus.write(at,v,origin+t);inject()
        _,cost,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,max_steps=8000000,io_read=read,io_write=write,instruction_hook=instruction)
        if collect and last_instruction is not None:profile[label(last_instruction[0])]+=cost-last_instruction[1]
        clock+=cost+32;assert final[1]==0 and all(final[i]==regs[i] for i in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little'),(name,'ABI')
        if name=='PO_NativeImmutableFight_Run':
            assert metadata_before==bytes(mem[SOURCE:SOURCE+8])+bytes(mem[OAM:OAM+256])+bytes(mem[JOB:JOB+21]) and catalog_before==bytes(mem[CATALOG:CATALOG+50])
            if not final[24]:assert bytes(mem[FIELD:FIELD+4])==field_before,(name,'field atomic')
        allowed=set(range(0x20,0x60))|set(range(ds,bss))|set(range(0xd00,4352))
        for at,n in SPANS:allowed.update(range(at,at+n))
        assert set(writes)<=allowed and set(reads)<=allowed,(name,'bounds',sorted(set(writes)-allowed),sorted(set(reads)-allowed))
        used=[at for at in writes if at>=0xd00];peak=max(peak,4352-min(used) if used else 0)
        for at,n in SPANS:assert mem[at-1]==mem[at+n]==165,(name,'guard',hex(at))
        assert bus.port&16 and bus.pending is None and bus.pending_store is None
        return final[24],cost
    def expected_commands(m,image,layout,raw,blank):
        v=layout['immutable_sources'];rows=[]
        for y in range(144):
            rid,aa,bb,x,ax,bx=struct.unpack_from('<HHHBBB',raw,y*9);s=next(s for s in v['segments'] if s['first_ID']<=rid<s['first_ID']+s['rows']);at=s['address']+(rid-s['first_ID'])*22
            rows.append((struct.pack('<HB',at&65535,(x-16)|((at>>9)&128)),struct.pack('<HBHB',aa,ax,bb,bx)))
        zero=struct.pack('<HB',v['zero_address']&65535,72|((v['zero_address']>>9)&128));empty=struct.pack('<HBHB',blank,88,blank,88)
        return b''.join(rows[y+1][0]+rows[y][1]+b'\x15' for y in range(143))+zero+rows[-1][1]+b'\x15'+(zero+empty+b'\x15')*7+rows[0][0]+empty+b'\x15'
    for number,(family,c,expected_rows) in enumerate(fixtures):
        m=c['match'];cfg=next(f for f in configs if (f['match'],f['snapshot_file'],f['snapshot'],f['tired'])==(m,c['snapshot_file'],c['snapshot'],c['tired']))
        snapshot=unpack(ROOT/'build/native-roster-display-v54'/c['snapshot_file'])[c['snapshot']];bind(ROOT/'build/native-roster-display-v54'/c['snapshot_file'])
        raw=bytearray(bind(a.layouts/f'fight-{m:02}.bin'));layout=json.loads(bind(a.layouts/f'fight-{m:02}.json'));raw[7962:8173]=bytes(snapshot[at-8192] for at in positions)
        legacy=bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{m:02}.bin');assert host.start(array(legacy),m,array(bytes(snapshot[at-8192] for at in positions)))
        expected_fg=(C.c_ubyte*432)();assert host.foreground_frame(array(snapshot[2048:2304]),cfg['height'],cfg['low_fe'],cfg['high_fe'],m,cfg['bottom'],expected_fg)
        boot=bytearray(65536);boot[0x5d:0x5f]=(4351).to_bytes(2,'little');boot[0x22]=0xb5;boot[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
        restore(boot,raw)
        for at,n in SPANS:mem[at-1:at+n+1]=b'\xa5'*(n+2)
        mem[OAM:OAM+256]=snapshot[2048:2304];mem[SOURCE:SOURCE+8]=struct.pack('<H6B',OAM,80,cfg['height'],cfg['low_fe'],cfg['high_fe'],m,cfg['bottom']);mem[FG:FG+4]=struct.pack('<HBB',FGROWS,91,0)
        put('po_epoch',91);put('po_opponent',m);put('po_native_prepare_open',1);put('po_native_source_front',1)
        assert call('PO_NativeImmutableSources_Init',{24:CATALOG&255,25:CATALOG>>8})[0]
        assert call('PO_NativeForegroundImmutable_Init',{24:INDEX&255,25:INDEX>>8,22:m})[0]
        assert call('PO_NativeDirectMetadata_Init',{24:READER&255,25:READER>>8,22:(WORK+432)&255,23:(WORK+432)>>8})[0]
        blank=int.from_bytes(mem[READER+18:READER+20],'little')
        assert call('PO_NativeImmutableCommands_Init',{24:COMMANDS&255,25:COMMANDS>>8,22:CATALOG&255,23:CATALOG>>8,20:blank&255,21:blank>>8,18:BATCH&255,19:BATCH>>8,16:90})[0]
        call('PO_TableReset',{});expected=expected_commands(m,raw,layout,expected_rows,blank)
        for buffer in a.buffers:
            for wide in a.wide:
                put('po_epoch',91);put('po_native_prepare_open',1);put('po_native_source_front',buffer^1)
                mem[JOB:JOB+21]=struct.pack('<8H5B',STREAM,COMMANDS,INDEX,FG,READER,SOURCE,WORK,448,cfg['top'],c['tired'],buffer,64 if wide else 48,wide)
                mem[FIELD:FIELD+4]=b'\xa5'*4;ready=(bytes(mem),bytes(bus.image));before=bytes(bus.image);stores=len(bus.stores);reads=len(bus.reads);stages={};observed=[];profile=Counter();dispatch=Counter()
                ok,cost=call('PO_NativeImmutableFight_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8},collect=True)
                assert ok,(family,m,c['snapshot'],c['tired'],buffer,wide,'Run',mem[STREAM:STREAM+26].hex(),mem[COMMANDS:COMMANDS+50].hex(),mem[READER:READER+28].hex(),mem[INDEX:INDEX+22].hex(),'rows',len(observed))
                semantic=b''.join(r[:2]+r[4:] for r in observed);assert len(observed)==144 and semantic==expected_rows,(family,m,'semantic',next((i for i,(x,y) in enumerate(zip(semantic,expected_rows)) if x!=y),None))
                assert bytes(mem[FGROWS:FGROWS+432])==bytes(expected_fg),(family,m,'foreground SRAM')
                command=65536+int.from_bytes(mem[FIELD:FIELD+2],'little');changes=bus.stores[stores:]
                assert len(changes)==1520 and [at for at,value in changes]==list(range(command,command+1520)) and bytes(bus.image[command:command+1520])==expected
                assert bytes(bus.image[:command])==before[:command] and bytes(bus.image[command+1520:])==before[command+1520:]
                assert mem[FIELD:FIELD+4]==struct.pack('<HBB',command-65536,21,112 if wide else 0)
                assert len(stages)==4 and sum(profile.values())==cost
                call_at=stages['PO_NativeForegroundSRAM_Fill'];mapper_at=stages['PO_NativeFieldBatch_Begin'];begin_at=stages['PO_NativeImmutableCommands_Begin'];finish_at=stages['PO_NativeImmutableCommands_Finish']
                assert 0<=call_at<mapper_at<begin_at<finish_at<cost
                transfer_reads=bus.reads[reads:];metadata=layout['native_row_lookup']['segments'][0]
                case=dict(family=family,match=m,tired=c['tired'],snapshot_file=c['snapshot_file'],snapshot=c['snapshot'],buffer=buffer,wide=wide,prepare_clocks=cost,entry_clocks=call_at,foreground_clocks=mapper_at-call_at,mapper_clocks=begin_at-mapper_at,rows_and_commands_clocks=finish_at-begin_at,finish_clocks=cost-finish_at,payload_reads=len(transfer_reads),payload_writes=len(changes),metadata_payload_reads=sum(metadata['address']<=at<metadata['address']+metadata['bytes'] for at in transfer_reads),semantic_sha256=hashlib.sha256(semantic).hexdigest(),command_sha256=hashlib.sha256(expected).hexdigest(),instruction_profile=dict(profile))
                case['dispatch_counts']=dict(dispatch)
                unpublished=(bytes(mem),bytes(bus.image));front=65536+int.from_bytes(mem[COMMANDS+4+(buffer^1)*2:COMMANDS+6+(buffer^1)*2],'little');old_front=bytes(bus.image[front:front+1520])
                assert call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
                assert get('po_command_front',2)==command-65536 and get('po_native_source_front')==buffer and not get('po_native_prepare_open') and bytes(bus.image[front:front+1520])==old_front
                path=out/f'c{number:02}-b{buffer}-w{wide}.commands';path.write_bytes(expected);bind(path)
                field_cases.append(case);last=(m,ready,unpublished,expected,cfg,c)
                print('PASS live immutable',family,m,'tired',c['tired'],'buffer',buffer,'wide',wide,'clocks',cost,'FG',case['foreground_clocks'],'rows',case['rows_and_commands_clocks'],flush=True)
        (out/'progress.json').write_text(json.dumps(field_cases,indent=2)+'\n')
    if a.faults:
        m,ready,unpublished,expected,cfg,c=last;buffer=a.buffers[-1];wide=a.wide[-1];base_image=ready[1];command=65536+int.from_bytes(unpublished[0][FIELD:FIELD+2],'little')
        for io in ('read','write'):
            for event in ('epoch','close','owner'):
                for position in (1,16,128):
                    restore(*ready);fault=(io,position,event);fault_seen=False
                    ok,cost=call('PO_NativeImmutableFight_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8});assert fault_seen and not ok and mem[FIELD:FIELD+4]==b'\xa5'*4,(io,event,position,'fault')
                    fault=None;assert not call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
                    assert all(command<=at<command+1520 for at,value in bus.stores)
                    assert bytes(bus.image[:command])==base_image[:command] and bytes(bus.image[command+1520:])==base_image[command+1520:]
                    fault_counts[io+'-'+event]+=1
        for mutate in ('buffer','owner','closed','work-alias','foreground-alias','reader-cache-alias','output-alias','zero-ID','source-not-ready'):
            restore(*ready);args={24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8}
            if mutate=='buffer':mem[JOB+18]=buffer^1
            elif mutate=='owner':put('po_native_source_front',buffer)
            elif mutate=='closed':put('po_native_prepare_open',0)
            elif mutate=='work-alias':mem[JOB+12:JOB+14]=(FGROWS).to_bytes(2,'little')
            elif mutate=='foreground-alias':mem[FG:FG+2]=(WORK).to_bytes(2,'little')
            elif mutate=='reader-cache-alias':mem[READER:READER+2]=(FGROWS).to_bytes(2,'little')
            elif mutate=='output-alias':args[22]=JOB&255;args[23]=JOB>>8
            elif mutate=='zero-ID':mem[COMMANDS+10:COMMANDS+12]=b'\xff\x7f'
            else:mem[CATALOG+25]=0
            field_before=bytes(mem[FIELD:FIELD+4]);ok,_=call('PO_NativeImmutableFight_Run',args);assert not ok and not bus.reads and not bus.stores and bytes(mem[FIELD:FIELD+4])==field_before,mutate
            fault_counts['preflight-rejection']+=1
        # Physical byte interruption of the full production pipeline is
        # recoverable through fresh initialization/admission and the real run.
        for event in ('epoch','close','owner'):
            restore(*ready);fault=('write',17,event);fault_seen=False;assert not call('PO_NativeImmutableFight_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})[0] and fault_seen;fault=None
            put('po_epoch',92);put('po_native_prepare_open',1);put('po_native_source_front',buffer^1);call('PO_TableReset',{})
            assert call('PO_NativeForegroundImmutable_Init',{24:INDEX&255,25:INDEX>>8,22:m})[0]
            assert call('PO_NativeDirectMetadata_Init',{24:READER&255,25:READER>>8,22:(WORK+432)&255,23:(WORK+432)>>8})[0]
            assert call('PO_NativeImmutableFight_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})[0]
            assert bytes(bus.image[command:command+1520])==expected and call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
            fault_counts['fresh-production-recovery']+=1
    for path in (Path(__file__),ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/build_native_tile_storage.py',ROOT/'tools/capture_native_display.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,compiler=build['compiler'],profiles=len({c['match'] for c in field_cases}),fields=field_cases,faults=dict(fault_counts),maximum_stack_bytes=peak,live_foreground_SRAM_production_executed=True,live_mapper_glyph_row_selection_executed=True,NR54_physical_decode_calls=sum(c['dispatch_counts'].get('PO_NativeIndependent_Decode',0) for c in field_cases),foreground_and_semantic_rows_equal_verified_original_C=True,all_SPI_commands_exact=True,old_front_and_all_source_pixels_unchanged=True,actual_atomic_publication_executed=True,oracle_foreground_supplied_to_AVR=False,per_field_payload_writes=1520,calibrated_graphics_sections_unchanged=True,full_preparation_measured=True,fits_optimistic_component_window=all(c['prepare_clocks']<=124439 for c in field_cases),full_preparation_deadline_verified=False,actual_new_raster_replayed=False,field469_verified=False,whole_bout_pacing_verified=False,new_original_ROM_execution=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS live immutable renderer',len(field_cases),'fields,',len({c['match'] for c in field_cases}),'profiles; stack',peak,'faults',dict(fault_counts),flush=True)
if __name__=='__main__':main()
