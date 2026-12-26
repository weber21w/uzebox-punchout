#!/usr/bin/env python3
"""Real immutable-row command construction/publication from verified semantic fields.

The input144-row arrays come from the original C row-selector proof. This is
NOT execution of foreground selection, metadata traversal, game or video IRQ.
"""
import argparse,hashlib,json,random,struct,subprocess
from collections import Counter
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI
ROOT=Path(__file__).resolve().parents[1]
SOURCES,COMMANDS,FIELD,ROWS,BATCH=0x200,0x240,0x2a0,0x400,0xb00

def main():
    p=argparse.ArgumentParser();p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    alloc=json.loads(bind(a.layouts/'validation.json'));assert alloc['passed'] and alloc['image_ABI']=='PN54'
    for path,h in alloc['source_bindings'].items():bind(path,h)
    fixtures=[]
    for family in ('roster','referee'):
        folder=ROOT/f'build/native-field-reuse-{family}-gcc16-v109';prior=json.loads(bind(folder/'validation.json'));assert prior['passed']
        for path,h in prior['source_bindings'].items():bind(path,h)
        seen=set()
        for c in prior['fields_tested']:
            key=(c['match'],c['snapshot_file'],c['snapshot'],c['tired'])
            if key in seen:continue
            seen.add(key);raw=bind(folder/f'c{len(seen)-1:02}.rows');assert len(raw)==1296
            fixtures.append((family,c,raw))
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n');bind(stub)
    shim=out/'io.c';shim.write_text('''#include <uzebox.h>
#include "NativeImmutableCommands.h"
volatile u8 po_epoch,po_native_prepare_open,po_native_source_front;
volatile u16 po_command_front;
volatile u8 po_native_initial_trim,po_native_erase_gap;
volatile u8 immutable_write_count,immutable_fail_write;
u8 PO_NativeSourcePair_Front(void){return po_native_source_front;}
#define PO_NativeSourceCache_Write immutable_raw_write
#include "PlayableNativeSourceCache.c"
#undef PO_NativeSourceCache_Write
u8 PO_NativeSourceCache_Write(u32 at,const u8 *from,u8 n){u8 ok=immutable_raw_write(at,from,n);++immutable_write_count;return immutable_write_count==immutable_fail_write?0:ok;}
u8 PO_NativeImmutableCommands_Run(PO_NativeImmutableCommands *s,const PO_NativeDirectRow *rows,u8 buffer,u8 start,u8 wide,PO_NativeDirectField *field){
 if(!PO_NativeImmutableCommands_Begin(s,buffer,start,wide))return 0;
 for(u8 i=0;i<144;++i)if(!PO_NativeImmutableCommands_Push(s,rows+i))return 0;
 return PO_NativeImmutableCommands_Finish(s,field);
}
''');bind(shim)
    flags=['-mmcu=atmega644','-Os','-mcall-prologues','-flto','-ffunction-sections','-fdata-sections','-DPO_NATIVE_ROW_STORAGE=1','-DSPIRAM_RELAX_GUARD=1','-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')];compat=[]
    compiler=subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).strip()
    if int(compiler.split('.')[0])>=16:
        h=out/'compat.h';h.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n');bind(h);compat=['-include',str(h)]
    targets=[]
    for kind in ('C','ASM'):
        folder=out/kind;folder.mkdir(exist_ok=True);sources=[ROOT/'src/NativeImmutableSources.c',ROOT/'src/NativeImmutableCommands.c',ROOT/'src/PlayableNativeImmutableCommands.c',shim,ROOT/'src/NativeSourceWrite22.s',ROOT/'kernel/spiram.s']
        if kind=='ASM':sources += [ROOT/'src/NativeImmutableAddress.s',ROOT/'src/NativeImmutableCommandPush.s',ROOT/'src/NativeImmutableCommandEmit.s']
        objects=[]
        for source in sources:
            bind(source);obj=folder/(source.stem+'.o');extra=['-x','assembler-with-cpp'] if source.suffix=='.s' else compat
            if kind=='C':extra=extra+['-DPO_IMMUTABLE_C_REFERENCE=1']
            elif source.name=='NativeImmutableSources.c':extra=extra+['-DPO_NativeImmutableSources_Address=PO_NativeImmutableSources_AddressUnused']
            elif source.name=='NativeImmutableCommands.c':extra=extra+['-DPO_NativeImmutableCommands_Push=PO_NativeImmutableCommands_PushUnused']
            subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(source),'-o',str(obj)],check=True);objects.append(obj)
        elf=folder/'commands.elf';binary=folder/'commands.bin';roots='-Wl,--gc-sections,--relax,-e,PO_NativeImmutableCommands_Run,-u,PO_NativeImmutableSources_Init,-u,PO_NativeImmutableCommands_Init,-u,PO_NativeImmutableCommands_Push,-u,PO_NativeImmutableCommands_Finish,-u,PO_NativeImmutableCommands_Publish,-u,__data_start,-u,__data_end,-u,__bss_end'
        subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-mcall-prologues','-flto','-nostdlib',roots,*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
        subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True);bind(elf);flash=bind(binary).ljust(65536,b'\0');program,symbols=load(elf);targets.append((kind,program,symbols,flash))
    images={};layouts={}
    for c in alloc['cases']:
        m=c['match'];images[m]=bind(a.layouts/f'fight-{m:02}.bin',c['sha256']);layouts[m]=json.loads(bind(a.layouts/f'fight-{m:02}.json'))
    counts=Counter();stack=Counter();timings=[];digest=hashlib.sha256();rng=random.Random(0x469110c0);mem=bus=clock=program=symbols=flash=kind=None;event=None;seen=False
    def put(n,v,size=1):mem[symbols[n]&65535:(symbols[n]&65535)+size]=v.to_bytes(size,'little')
    def get(n,size=1):return int.from_bytes(mem[symbols[n]&65535:(symbols[n]&65535)+size],'little')
    def restore(target,ram,image):
        nonlocal mem,bus,clock,program,symbols,flash,kind,event,seen
        kind,program,symbols,flash=target;mem=bytearray(ram);bus=CacheSPI(bytearray(image),mem);clock=0;event=None;seen=False
    def call(name,args):
        nonlocal clock,seen
        saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(args);final={};origin=clock
        def inject():
            nonlocal seen
            if event and not seen and len(bus.stores)>=event[0]:
                seen=True
                if event[1]=='epoch':put('po_epoch',(get('po_epoch')+1)&255)
                elif event[1]=='close':put('po_native_prepare_open',0)
                else:put('po_native_source_front',get('po_native_source_front')^1)
        def read(at,t):
            value=bus.read(at,origin+t);inject();return value
        def write(at,v,t):bus.write(at,v,origin+t);inject()
        before_rows=bytes(mem[ROWS:ROWS+1584]);before_sources=bytes(mem[SOURCES:SOURCES+50])
        _,cost,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=saved,registers_out=final,flash=flash,hardware_stack=True,max_steps=2000000,io_read=read,io_write=write)
        clock+=cost+32
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little'),(kind,name,'ABI')
        assert bytes(mem[ROWS:ROWS+1584])==before_rows
        if not name.endswith('Sources_Init'):assert bytes(mem[SOURCES:SOURCES+50])==before_sources
        ds,bss=(symbols[n]&65535 for n in ('__data_start','__bss_end'));common=set(range(0x20,0x60))|set(range(ds,bss))|set(range(0xd00,4352))
        writable=common|set(range(COMMANDS,COMMANDS+50))|set(range(FIELD,FIELD+4))|set(range(BATCH,BATCH+250))
        if name.endswith('Sources_Init'):writable |=set(range(SOURCES,SOURCES+50))
        assert set(writes)<=writable and set(reads)<=(writable|set(range(SOURCES,SOURCES+50))|set(range(ROWS,ROWS+1584))),(kind,name,'bounds',sorted(set(writes)-writable))
        used=[x for x in writes if x>=0xd00];stack[kind]=max(stack[kind],4352-min(used) if used else 0)
        assert bus.port&16 and bus.pending is None and bus.pending_store is None
        for at,n in ((SOURCES,50),(COMMANDS,50),(FIELD,4),(ROWS,1584),(BATCH,250)):assert mem[at-1]==mem[at+n]==165,(kind,name,'guard',at)
        return final[24],cost
    init_args={24:COMMANDS&255,25:COMMANDS>>8,22:SOURCES&255,23:SOURCES>>8,18:BATCH&255,19:BATCH>>8}
    def run_args(buffer,wide):return {24:COMMANDS&255,25:COMMANDS>>8,22:ROWS&255,23:ROWS>>8,20:buffer,18:64 if wide else 48,16:wide,14:FIELD&255,15:FIELD>>8}
    def expected_commands(m,raw,blank):
        v=layouts[m]['immutable_sources'];rows=[]
        for y in range(144):
            rid,a,b,x,ax,bx=struct.unpack_from('<HHHBBB',raw,y*9);s=next(s for s in v['segments'] if s['first_ID']<=rid<s['first_ID']+s['rows']);at=s['address']+(rid-s['first_ID'])*22
            rows.append((struct.pack('<HB',at&65535,(x-16)|((at>>9)&128)),struct.pack('<HBHB',a,ax,b,bx)))
        zero=struct.pack('<HB',v['zero_address']&65535,72|((v['zero_address']>>9)&128));empty=struct.pack('<HBHB',blank,88,blank,88)
        return b''.join(rows[y+1][0]+rows[y][1]+b'\x15' for y in range(143))+zero+rows[-1][1]+b'\x15'+(zero+empty+b'\x15')*7+rows[0][0]+empty+b'\x15'
    last=None
    for number,(family,c,raw) in enumerate(fixtures):
        m=c['match'];metadata=layouts[m]['native_row_lookup']['segments'][0]['address'];blank=int.from_bytes(images[m][metadata+16:metadata+18],'little');expected=expected_commands(m,raw,blank);assert len(expected)==1520
        seeded=[]
        for target in targets:
            boot=bytearray(65536);boot[0x5d:0x5f]=(4351).to_bytes(2,'little');boot[0x22]=0xb5
            restore(target,boot,images[m])
            ds,de=(symbols[n]&65535 for n in ('__data_start','__data_end'));mem[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
            for at,n in ((SOURCES,50),(COMMANDS,50),(FIELD,4),(ROWS,1584),(BATCH,250)):mem[at-1:at+n+1]=b'\xa5'*(n+2)
            mem[ROWS:ROWS+1584]=b''.join(raw[y*9:y*9+2]+b'\0\0'+raw[y*9+2:y*9+9] for y in range(144))
            put('po_epoch',91);put('po_native_prepare_open',1);put('po_native_source_front',1)
            assert call('PO_NativeImmutableSources_Init',{24:SOURCES&255,25:SOURCES>>8})[0],(m,'source Init')
            assert call('PO_NativeImmutableCommands_Init',{**init_args,20:blank&255,21:blank>>8,16:90})[0]
            seeded.append(bytes(mem))
        for buffer in (0,1):
            for wide in (0,1):
                results=[];costs=[];ready=[]
                for target,seed in zip(targets,seeded):
                    restore(target,seed,images[m]);put('po_native_source_front',buffer^1);before=bytes(bus.image);front=65536+int.from_bytes(mem[COMMANDS+4+(buffer^1)*2:COMMANDS+6+(buffer^1)*2],'little');command=65536+int.from_bytes(mem[COMMANDS+4+buffer*2:COMMANDS+6+buffer*2],'little')
                    start_read=len(bus.reads);ok,cost=call('PO_NativeImmutableCommands_Run',run_args(buffer,wide));assert ok,(family,number,buffer,wide,kind,'run',mem[COMMANDS:COMMANDS+50].hex())
                    assert len(bus.reads)==start_read and len(bus.stores)==1520 and [at for at,value in bus.stores]==list(range(command,command+1520))
                    assert bytes(bus.image[command:command+1520])==expected,(family,number,buffer,wide,kind,'commands',next((i for i,(x,y) in enumerate(zip(bus.image[command:command+1520],expected)) if x!=y),None))
                    assert bytes(bus.image[:command])==before[:command] and bytes(bus.image[command+1520:])==before[command+1520:] and bytes(bus.image[front:front+1520])==before[front:front+1520]
                    assert bytes(mem[FIELD:FIELD+4])==struct.pack('<HBB',command-65536,21,112 if wide else 0)
                    ready.append((bytes(mem),bytes(bus.image)))
                    assert call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
                    assert get('po_command_front',2)==command-65536 and get('po_native_initial_trim')==21 and get('po_native_erase_gap')==(112 if wide else 0) and get('po_native_source_front')==buffer and get('po_native_prepare_open')==0 and mem[COMMANDS+43]==3
                    results.append((bytes(mem[COMMANDS:COMMANDS+50]),bytes(mem[BATCH:BATCH+250]),bytes(mem[FIELD:FIELD+4]),tuple(bus.stores)));costs.append(cost)
                assert results[0]==results[1],(family,number,buffer,wide,'C/ASM')
                counts['fields']+=1;timings.append(dict(family=family,match=m,tired=c['tired'],snapshot_file=c['snapshot_file'],snapshot=c['snapshot'],buffer=buffer,wide=wide,C_clocks=costs[0],ASM_clocks=costs[1]));digest.update(repr((family,number,buffer,wide,results[0])).encode())
                if m==11 and not c['tired'] and not buffer and not wide:last=(seeded,ready,expected)
        print('PASS immutable field',family,number,'match',m,'last clocks',costs,flush=True)
    # A genuine production-path failure must reject publication; a fresh
    # admission rebuilds the same back commands without touching source rows.
    seeded,ready,expected=last;m=11
    for fault_kind in ('epoch','close','owner','provider'):
        for position in (1,750,1520):
            results=[]
            for target,seed in zip(targets,seeded):
                restore(target,seed,images[m]);put('po_native_source_front',1)
                if fault_kind=='provider':put('immutable_fail_write',1 if position==1 else 9 if position==750 else 17)
                else:event=(position,fault_kind)
                ok,cost=call('PO_NativeImmutableCommands_Run',run_args(0,0));assert not ok and mem[FIELD:FIELD+4]==b'\xa5'*4,(fault_kind,position,kind,'failure')
                if fault_kind!='provider':assert seen
                event=None;assert not call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
                assert all(65536+int.from_bytes(seed[COMMANDS+4:COMMANDS+6],'little')<=at<65536+int.from_bytes(seed[COMMANDS+4:COMMANDS+6],'little')+1520 for at,value in bus.stores)
                put('po_epoch',92);put('po_native_prepare_open',1);put('po_native_source_front',1);put('immutable_fail_write',0);put('immutable_write_count',0)
                assert call('PO_NativeImmutableCommands_Run',run_args(0,0))[0]
                at=65536+int.from_bytes(mem[FIELD:FIELD+2],'little');assert bytes(bus.image[at:at+1520])==expected
                assert call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
                results.append((bytes(mem[COMMANDS:COMMANDS+50]),bytes(mem[FIELD:FIELD+4]),tuple(bus.stores)))
            assert results[0]==results[1],(fault_kind,position,'fault C/ASM');counts['failure-and-fresh-recovery']+=1
    # Changing ownership/closing before Begin must perform no SPI at all.
    for owner in (0,1,2,255):
        for opened in (0,1):
            for target,seed in zip(targets,seeded):
                restore(target,seed,images[m]);put('po_native_source_front',owner);put('po_native_prepare_open',opened)
                ok,_=call('PO_NativeImmutableCommands_Run',run_args(0,0));assert bool(ok)==bool(owner==1 and opened)
                if not ok:assert not bus.reads and not bus.stores and not call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
            counts['admission-before-SPI']+=1
    for path in (Path(__file__),ROOT/'src/NativeImmutableCommands.h',ROOT/'src/NativeImmutableSources.h',ROOT/'src/PlayableNativeSourceCache.c',ROOT/'src/NativeDirectCommandEmit.s',ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,compiler=compiler,actual_AVR_and_kernel_SPI=True,actual_publication_executed=True,counts=dict(counts),profiles=14,exact_C_ASM_state_and_SPI_commands=True,exact_reference_row_source_IDs_and_actor_PCs=True,old_front_and_all_source_pixels_unchanged=True,per_field_payload_writes=1520,per_field_payload_reads=0,semantic_fields_supplied_by_verified_original_C=True,metadata_and_foreground_production_executed=False,full_preparation_deadline_verified=False,field469_verified=False,whole_bout_pacing_verified=False,maximum_stack_bytes=dict(stack),fields=timings,result_sha256=digest.hexdigest(),source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS immutable commands',dict(counts),dict(stack),digest.hexdigest(),flush=True)
if __name__=='__main__':main()
