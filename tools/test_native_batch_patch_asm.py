#!/usr/bin/env python3
"""Real AVR C/ASM temporal batching, with independent command-byte expectations."""
import argparse,hashlib,json,random,struct,subprocess
from collections import Counter
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI
ROOT=Path(__file__).resolve().parents[1]
CATALOG,COMMANDS,CACHE,ROW,BATCH=0x200,0x280,0x380,0x400,0x600
SPANS=((CATALOG,50),(COMMANDS,50),(CACHE,34),(ROW,11),(BATCH,250))
def main():
    p=argparse.ArgumentParser();p.add_argument('--prepared',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--random-cases',type=int,default=128);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=True,parents=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();d=hashlib.sha256(raw).hexdigest();assert h is None or d==h,path
        assert bindings.get(str(path),d)==d,path;bindings[str(path)]=d;return raw
    prepared=a.prepared.resolve();proof=json.loads(bind(prepared/'validation.json'));assert proof['passed']
    for path,h in proof['source_bindings'].items():bind(path,h)
    # External non-LTO C entry retains its literal rejection semantics.
    reference=out/'reference.o';refelf=out/'reference.elf';refbin=out/'reference.bin';source=ROOT/'src/NativeImmutableBatchPatch.c';bind(source)
    flags=['-mmcu=atmega644','-Os','-mcall-prologues','-ffunction-sections','-fdata-sections','-fno-lto','-DPO_NATIVE_ROW_STORAGE=1','-I'+str(prepared),'-I'+str(ROOT/'src')]
    for name in ('Row','Window','Write','Fail'):flags+=['-DPO_NativeImmutableBatchPatch_'+name+'=PO_NativeImmutableBatchPatch_'+name+'Reference']
    if (prepared/'compat.h').is_file():flags+=['-include',str(prepared/'compat.h')]
    subprocess.run([tool('avr-gcc'),*flags,'-c',str(source),'-o',str(reference)],check=True)
    command=json.loads(bind(prepared/'link-command.json'));keep=('PO_NativeImmutableSources_Init','PO_NativeImmutableCommands_Init','PO_NativeImmutableCommands_Begin','__data_start','__data_end','__bss_end')
    command=[s for s in command if not s.startswith('-Wl,-u,') or s.split(',')[-1] in keep]
    command.append('-Wl,-u,PO_NativeImmutableCommands_Begin')
    command=[s.replace('-e,PO_NativeImmutableFight_Run','-e,PO_NativeImmutableBatchPatch_RowReference').replace(str(prepared/'renderer.map'),str(out/'reference.map')) for s in command]
    command=[str(refelf) if s==str(prepared/'renderer.elf') else s for s in command];command.insert(command.index('-lc'),str(reference))
    (out/'reference-link-command.json').write_text(json.dumps(command,indent=2)+'\n');bind(out/'reference-link-command.json');subprocess.run(command,check=True);subprocess.run([tool('avr-objcopy'),'-O','binary',str(refelf),str(refbin)],check=True)
    targets=[]
    for kind,elf,binary in (('C',refelf,refbin),('ASM',prepared/'renderer.elf',prepared/'renderer.bin')):
        program,symbols=load(elf);bind(elf);flash=bind(binary).ljust(65536,b'\0');targets.append((kind,program,symbols,flash))
    rng=random.Random(0x46911402);counts=Counter();digest=hashlib.sha256();stack=Counter();boots={};images={};layouts={};timings=[]
    def call(target,mem,bus,name,args,origin=0,fault=None):
        kind,program,symbols,flash=target;registers={r:rng.randrange(256) for r in (*range(2,18),28,29)};registers.update(args);final={}
        def inject():
            if fault and not fault[3] and len(bus.stores)>=fault[0]:
                fault[3]=True
                name='po_epoch' if fault[1]=='epoch' else 'po_native_prepare_open' if fault[1]=='close' else 'po_native_source_front'
                mem[symbols[name]&65535]=92 if fault[1]=='epoch' else 0 if fault[1]=='close' else fault[2]
        def read(at,t):v=bus.read(at,origin+t);inject();return v
        def write(at,v,t):bus.write(at,v,origin+t);inject()
        _,cost,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=registers,registers_out=final,flash=flash,hardware_stack=True,max_steps=1000000,io_read=read,io_write=write)
        assert final[1]==0 and all(final[r]==registers[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little'),(kind,name,'ABI')
        ds,bss=(symbols[n]&65535 for n in ('__data_start','__bss_end'));allowed=set(range(0x20,0x60))|set(range(ds,bss))|set(range(0xd00,4352))
        for at,n in SPANS:allowed.update(range(at,at+n));assert mem[at-1]==mem[at+n]==165,(kind,name,'guard',hex(at))
        assert set(writes)<=allowed and set(reads)<=allowed,(kind,name,'bounds',sorted(set(writes)-allowed),sorted(set(reads)-allowed))
        used=[at for at in writes if at>=0xd00];stack[kind]=max(stack[kind],4352-min(used) if used else 0)
        assert bus.pending is None and bus.pending_store is None and bus.port&16
        return final[24],cost
    for m in range(14):
        images[m]=bind(ROOT/f'build/native-immutable-reuse-allocated-v113/fight-{m:02}.bin');layouts[m]=json.loads(bind(ROOT/f'build/native-immutable-reuse-allocated-v113/fight-{m:02}.json'))
        for ti,target in enumerate(targets):
            _,_,symbols,flash=target;mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5;ds,de=(symbols[n]&65535 for n in ('__data_start','__data_end'));mem[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
            for at,n in SPANS:mem[at-1:at+n+1]=b'\xa5'*(n+2)
            for name,value in (('po_epoch',91),('po_opponent',m),('po_native_prepare_open',1),('po_native_source_front',1)):mem[symbols[name]&65535]=value
            bus=CacheSPI(bytearray(images[m]),mem)
            assert call(target,mem,bus,'PO_NativeImmutableSources_Init',{24:CATALOG&255,25:CATALOG>>8})[0]
            assert call(target,mem,bus,'PO_NativeImmutableCommands_Init',{24:COMMANDS&255,25:COMMANDS>>8,22:CATALOG&255,23:CATALOG>>8,20:0x34,21:0x12,18:BATCH&255,19:BATCH>>8,16:90})[0]
            boots[m,ti]=bytes(mem)
    def compare(label,m,mask,buffer=0,capacity=90,mutate=None,fault=None,expected_ok=None):
        results=[];costs=[];layout=layouts[m]['immutable_sources'];rows=[]
        for i in range(144):rows.append(struct.pack('<IHHBBB',rng.randrange(layout['rows']),rng.randrange(1,16384),rng.randrange(1,32768),rng.randrange(16,144),rng.randrange(256),rng.randrange(256)))
        initial=bytearray(images[m]);command_at=65536+int.from_bytes(boots[m,0][CATALOG+8+buffer*2:CATALOG+10+buffer*2],'little')
        for i in range(152):initial[command_at+i*10:command_at+i*10+10]=rng.randbytes(9)+b'\x15'
        expected=bytearray(initial);indices=[i for i in range(144) if mask[i>>3]&(1<<(i&7))]
        batch=rng.randbytes(250)
        for ti,target in enumerate(targets):
            mem=bytearray(boots[m,ti]);symbols=target[2];mem[symbols['po_native_source_front']&65535]=buffer^1;bus=CacheSPI(bytearray(initial),mem);clock=0
            ok,cost=call(target,mem,bus,'PO_NativeImmutableCommands_Begin',{24:COMMANDS&255,25:COMMANDS>>8,22:buffer,20:48,18:0});assert ok;clock+=cost+32
            mem[CACHE:CACHE+34]=struct.pack('<HIH8B18s',CATALOG,0,0,m,91,0,2,buffer^1,buffer,1,3,bytes(mask));mem[BATCH:BATCH+250]=batch;mem[COMMANDS+46]=capacity;args={24:CACHE&255,25:CACHE>>8,22:COMMANDS&255,23:COMMANDS>>8,20:80,18:ROW&255,19:ROW>>8}
            first=True;accepted=[];local_fault=[fault[0],fault[1],buffer,False] if fault else None;costs_this=0;catalog_before=bytes(mem[CATALOG:CATALOG+50])
            for i in indices:
                mem[ROW:ROW+11]=rows[i];args[20]=i+80
                if first and mutate:mutate(mem,args,symbols)
                first=False;row_before=bytes(mem[ROW:ROW+11]);catalog_before=bytes(mem[CATALOG:CATALOG+50]);name='PO_NativeImmutableBatchPatch_RowReference' if ti==0 else 'PO_NativeImmutableBatchPatch_Row'
                ok,cost=call(target,mem,bus,name,args,clock,local_fault);clock+=cost+32;costs_this+=cost
                assert bytes(mem[ROW:ROW+11])==row_before and bytes(mem[CATALOG:CATALOG+50])==catalog_before and bytes(mem[BATCH+90:BATCH+250])==batch[90:]
                if not ok:break
                accepted.append(i)
            else:ok=1
            assert all(command_at<=at<command_at+1520 for at,value in bus.stores) and not bus.reads,(label,'SPI ownership')
            if not mutate and not fault:
                assert ok and mem[COMMANDS+45]==mem[COMMANDS+25]==0
                for i in indices:
                    rid,aa,bb,x,ax,bx=struct.unpack('<IHHBBB',rows[i]);span=next(s for s in layout['segments'] if s['first_ID']<=rid<s['first_ID']+s['rows']);at=span['address']+(rid-span['first_ID'])*22;record=i-1 if i else 151
                    expected[command_at+record*10:command_at+record*10+3]=struct.pack('<HB',at&65535,(x-16)|((at>>9)&128));expected[command_at+i*10+3:command_at+i*10+9]=struct.pack('<HBHB',aa,ax,bb,bx)
                assert bytes(bus.image)==bytes(expected),(label,m,ti,'independent command bytes')
                runs=sum(not i or i-1 not in indices for i in indices);assert len(bus.stores)==len(indices)*10-runs,(label,'payload')
            if fault:assert local_fault[3] and not ok
            if expected_ok is not None:assert ok==expected_ok,(label,'expected result')
            results.append((ok,bytes(mem[CACHE:CACHE+34]),bytes(mem[COMMANDS:COMMANDS+50]),bytes(mem[BATCH:BATCH+250]),bytes(bus.image),bus.stores));costs.append(costs_this)
        assert results[0]==results[1],(label,m,'C/ASM state/commands',[(r[0],r[1].hex(),r[2].hex(),len(r[-1])) for r in results])
        counts[label]+=1;digest.update(label.encode()+bytes((m,buffer,capacity))+bytes(mask)+results[0][1]+results[0][2]+hashlib.sha256(results[0][4]).digest());timings.append((label,len(indices),*costs))
    for m in range(14):
        for buffer in (0,1):
            compare('all-rows',m,b'\xff'*18,buffer)
            compare('gapped-rows',m,b'\x55'*18,buffer)
            compare('first-last',m,b'\x01'+bytes(16)+b'\x80',buffer)
    for i in range(a.random_cases):compare('seeded-mask',i%14,rng.randbytes(18),i&1,10*(1+i%9))
    single=b'\x01'+bytes(17)
    mutations=[]
    for reg in (24,22,18):mutations.append(('NULL',lambda s,a,n,reg=reg:a.update({reg:0,reg+1:0})))
    for at,v in ((CACHE+10,1),(CACHE+11,1),(COMMANDS+42,1),(COMMANDS+43,2),(COMMANDS+25,2),(COMMANDS+45,1),(COMMANDS+46,9),(COMMANDS+46,91),(COMMANDS+23,0),(CACHE+9,90),(CATALOG+25,0)):
        mutations.append(('state-rejection',lambda s,a,n,at=at,v=v:s.__setitem__(at,v)))
    for at,v in ((ROW,b'\xff'*4),(ROW+4,bytes(2)),(ROW+5,b'\x40'),(ROW+6,bytes(2)),(ROW+7,b'\x80'),(ROW+8,b'\x0f'),(ROW+8,b'\x90')):
        mutations.append(('row-rejection',lambda s,a,n,at=at,v=v:s.__setitem__(slice(at,at+len(v)),v)))
    for label,mutate in mutations:compare(label,11,single,mutate=mutate,expected_ok=0)
    for event in ('epoch','close','owner'):
        for position in (1,4,32,90,180,639):compare('interrupted-batch',11,b'\xff'*8+bytes(10),fault=(position,event),expected_ok=0)
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,actual_AVR=True,compiler=proof['compiler'],exact_C_ASM=True,independent_temporal_bytes_exact=True,both_command_buffers_verified=True,profiles=14,counts=dict(counts),cases=sum(counts.values()),result_sha256=digest.hexdigest(),maximum_stack_bytes=dict(stack),case_clocks=timings,new_static_SRAM_bytes=0,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS batch patch ASM',dict(counts),'stack',dict(stack),flush=True)
if __name__=='__main__':main()
