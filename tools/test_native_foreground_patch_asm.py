#!/usr/bin/env python3
"""Compare the actual ASM partial FG producer with the frozen v113 AVR C body."""
import argparse,hashlib,json,random,struct,subprocess
from collections import Counter
from pathlib import Path
from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI
from capture_native_display import unpack,metadata
from avr_tools import tool
ROOT=Path(__file__).resolve().parents[1]
ROWS,MASK,SOURCE,INDEX,CATALOG,FRAME,OAM,WORK=0x200,0x600,0x680,0x6a0,0x6c0,0x7a0,0x900,0xa20
SPANS=((ROWS,432),(MASK,18),(SOURCE,8),(INDEX,22),(CATALOG,50),(FRAME,4),(OAM,256),(WORK,448))
def main():
    p=argparse.ArgumentParser();p.add_argument('--prepared',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--random-cases',type=int,default=128);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();d=hashlib.sha256(raw).hexdigest();assert h is None or h==d,path
        assert bindings.get(str(path),d)==d,path;bindings[str(path)]=d;return raw
    prepared=a.prepared.resolve();proof=json.loads(bind(prepared/'validation.json'));assert proof['passed']
    for path,h in proof['source_bindings'].items():bind(path,h)
    # A C body taken from a whole-program link can have guards specialized
    # to its sole caller. Compile this reference as an external non-LTO TU
    # so malformed ABI inputs exercise the literal C contract too.
    obj=out/'reference.o';refelf=out/'reference.elf';refbin=out/'reference.bin'
    source=ROOT/'src/NativeForegroundRowsPatch.c';bind(source)
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-mcall-prologues','-ffunction-sections','-fdata-sections','-fno-lto','-DPO_NATIVE_ROW_STORAGE=1','-DPO_NativeForegroundSRAM_Patch=PO_NativeForegroundSRAM_PatchReference','-I'+str(prepared),'-I'+str(ROOT/'src'),'-c',str(source),'-o',str(obj)],check=True)
    command=json.loads(bind(prepared/'link-command.json'));keep=('PO_NativeImmutableSources_Init','PO_NativeForegroundImmutable_Init','__data_start','__data_end','__bss_end')
    command=[s for s in command if not s.startswith('-Wl,-u,') or s.split(',')[-1] in keep]
    command=[s.replace('-e,PO_NativeImmutableFight_Run','-e,PO_NativeForegroundSRAM_PatchReference').replace(str(prepared/'renderer.map'),str(out/'reference.map')) for s in command]
    command=[str(refelf) if s==str(prepared/'renderer.elf') else s for s in command];command.insert(command.index('-lc'),str(obj))
    (out/'reference-link-command.json').write_text(json.dumps(command,indent=2)+'\n');bind(out/'reference-link-command.json')
    subprocess.run(command,check=True);subprocess.run([tool('avr-objcopy'),'-O','binary',str(refelf),str(refbin)],check=True)
    targets=[]
    for kind,folder in (('C',out),('ASM',prepared)):
        if kind=='C':
            program,symbols=load(refelf);bind(refelf);flash=bind(refbin).ljust(65536,b'\0');targets.append((kind,program,symbols,flash,proof['compiler']));continue
        proof=json.loads(bind(folder/'validation.json'));assert proof['passed']
        for path,h in proof['source_bindings'].items():bind(path,h)
        program,symbols=load(folder/'renderer.elf');bind(folder/'renderer.elf');flash=bind(folder/'renderer.bin').ljust(65536,b'\0');targets.append((kind,program,symbols,flash,proof['compiler']))
    rng=random.Random(0x46911401);counts=Counter();stack=Counter();clocks=[];digest=hashlib.sha256();boots={};images={}
    def call(target,state,image,name,args,fault=None):
        kind,program,symbols,flash,version=target;mem=bytearray(state);bus=CacheSPI(bytearray(image),mem);regs={r:rng.randrange(256) for r in (*range(2,18),28,29)};regs.update(args);final={};seen=False
        ds,de,bss=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'))
        def inject():
            nonlocal seen
            if fault and not seen and len(bus.reads)>=fault[0]:
                seen=True
                if fault[1]=='epoch':mem[symbols['po_epoch']&65535]=92
                else:mem[symbols['po_native_prepare_open']&65535]=0
        def read(at,t):v=bus.read(at,t);inject();return v
        def write(at,v,t):bus.write(at,v,t);inject()
        actual_name='PO_NativeForegroundSRAM_PatchReference' if kind=='C' and name=='PO_NativeForegroundSRAM_Patch' else name
        _,cost,_,writes,reads=run(program,symbols[actual_name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,max_steps=1000000,io_read=read,io_write=write)
        assert final[1]==0 and all(final[r]==regs[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little'),(kind,name,'ABI')
        allowed=set(range(0x20,0x60))|set(range(ds,bss))|set(range(0xd00,4352))
        for at,n in SPANS:allowed.update(range(at,at+n));assert mem[at-1]==mem[at+n]==165,(kind,'guard',hex(at))
        assert set(writes)<=allowed and set(reads)<=allowed,(kind,'bounds',sorted(set(writes)-allowed),sorted(set(reads)-allowed))
        assert not bus.stores and bus.pending is None and bus.pending_store is None and bus.port&16
        used=[at for at in writes if at>=0xd00];stack[kind]=max(stack[kind],4352-min(used) if used else 0)
        return final[24],cost,mem,bus.reads,seen
    args={24:INDEX&255,25:INDEX>>8,22:SOURCE&255,23:SOURCE>>8,20:WORK&255,21:WORK>>8,18:448&255,19:448>>8,16:FRAME&255,17:FRAME>>8,14:CATALOG&255,15:CATALOG>>8,12:MASK&255,13:MASK>>8}
    for m in range(14):
        image=bind(ROOT/f'build/native-immutable-reuse-allocated-v113/fight-{m:02}.bin');images[m]=image
        snapshots=unpack(ROOT/f'build/native-roster-display-v54/m{m:02}-pressure.snapshots.z');bind(ROOT/f'build/native-roster-display-v54/m{m:02}-pressure.snapshots.z');snapshot=snapshots[0];meta=metadata(snapshot)
        for ti,target in enumerate(targets):
            _,program,symbols,flash,_=target;state=bytearray(65536);state[0x5d:0x5f]=(4351).to_bytes(2,'little');state[0x22]=0xb5
            ds,de=(symbols[n]&65535 for n in ('__data_start','__data_end'));state[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
            for at,n in SPANS:state[at-1:at+n+1]=b'\xa5'*(n+2)
            for name,value in (('po_epoch',91),('po_opponent',m),('po_native_prepare_open',1),('po_native_source_front',1)):
                if name in symbols:state[symbols[name]&65535]=value
            state[OAM:OAM+256]=snapshot[2048:2304];state[SOURCE:SOURCE+8]=struct.pack('<H6B',OAM,80,meta['height_shadow'],meta['low_fe'],meta['high_fe'],m,meta['bottom_scroll']);state[FRAME:FRAME+4]=struct.pack('<HBB',ROWS,77,1)
            ok,_,state,_,_=call(target,state,image,'PO_NativeImmutableSources_Init',{24:CATALOG&255,25:CATALOG>>8});assert ok
            ok,_,state,_,_=call(target,state,image,'PO_NativeForegroundImmutable_Init',{24:INDEX&255,25:INDEX>>8,22:m});assert ok;boots[m,ti]=bytes(state)
    def compare(label,m,mask,mutate=None,fault=None,expect=None):
        initial=rng.randbytes(432);work=rng.randbytes(448);results=[];costs=[]
        for ti,target in enumerate(targets):
            state=bytearray(boots[m,ti]);state[ROWS:ROWS+432]=initial;state[WORK:WORK+448]=work;state[MASK:MASK+18]=mask;passed_args=dict(args)
            if mutate:mutate(state,passed_args,target[2])
            before=bytes(state);ok,cost,mem,reads,seen=call(target,state,images[m],'PO_NativeForegroundSRAM_Patch',passed_args,fault)
            assert mem[WORK+348:WORK+448]==before[WORK+348:WORK+448],(label,'mapper changed')
            assert all(mem[ROWS+i*3:ROWS+i*3+3]==initial[i*3:i*3+3] for i in range(144) if not mask[i>>3]&(1<<(i&7))),(label,'unmasked row changed')
            for at,n in ((SOURCE,8),(OAM,256),(CATALOG,50),(MASK,18)):assert mem[at:at+n]==before[at:at+n],(label,'input changed',at)
            results.append((ok,bytes(mem[FRAME:FRAME+4]),bytes(mem[INDEX:INDEX+22]),bytes(mem[ROWS:ROWS+432]),bytes(mem[WORK:WORK+18]),reads,seen));costs.append(cost)
        assert results[0]==results[1],(label,m,'C/ASM',[(r[0],r[1].hex(),r[2].hex(),len(r[5]),r[6]) for r in results])
        if expect is not None:assert results[0][0]==expect,(label,m,'result')
        if fault:assert results[0][-1] and not results[0][0]
        counts[label]+=1;digest.update(repr((label,m,mask.hex(),results[0])).encode());clocks.append((label,m,*costs))
        return results[0]
    for m in range(14):
        compare('empty-mask',m,bytes(18),expect=1)
        compare('full-mask',m,b'\xff'*18,expect=1)
        for y in (80,81,83,87,88,115,143,215,216,222,223):
            mask=bytearray(18);mask[(y-80)>>3]=1<<((y-80)&7);compare('one-row',m,mask,expect=1)
        compare('gaps',m,b'\x55'*18,expect=1)
    for i in range(a.random_cases):compare('seeded-mask',i%14,rng.randbytes(18),expect=1)
    mutations=[]
    for reg in (24,22,20,16,14,12):mutations.append((f'NULL-{reg}',lambda s,a,n,reg=reg:a.update({reg:0,reg+1:0})))
    for at,val in ((SOURCE,bytes(2)),(FRAME,bytes(2)),(SOURCE+3,b'\x00'),(SOURCE+4,b'\x20'),(SOURCE+5,b'\x04'),(SOURCE+6,b'\xff'),(CATALOG+25,b'\x02'),(INDEX+12,bytes(2)),(INDEX+14,bytes(2)),(INDEX+16,b'\xff\xff'),(INDEX+21,b'\x01'),(INDEX+20,b'\x5a')):
        mutations.append(('old-source-epoch' if at==INDEX+20 else 'state-'+str(at),lambda s,a,n,at=at,val=val:s.__setitem__(slice(at,at+len(val)),val)))
    mutations.append(('capacity',lambda s,a,n:a.update({18:175,19:1})))
    mutations.append(('closed',lambda s,a,n:s.__setitem__(n['po_native_prepare_open']&65535,0)))
    for label,mutate in mutations:compare(label,11,b'\xff'*18,mutate,expect=1 if label=='old-source-epoch' else 0)
    for event in ('epoch','close'):
        for position in (1,16,128):compare('interrupted',11,b'\xff'*18,fault=(position,event),expect=0)
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py',ROOT/'tools/capture_native_display.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,actual_AVR=True,compiler=targets[1][-1],C_reference_compiler=targets[0][-1],exact_C_ASM=True,profiles=14,counts=dict(counts),cases=sum(counts.values()),maximum_stack_bytes=dict(stack),case_clocks=clocks,result_sha256=digest.hexdigest(),masked_rows_and_events_exact=True,mapper_and_inputs_unchanged=True,no_SPI_writes=True,new_static_SRAM_bytes=0,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS foreground patch ASM',dict(counts),'stack',dict(stack),flush=True)
if __name__=='__main__':main()
