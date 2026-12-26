#!/usr/bin/env python3
"""Execute direct NR54 C/ASM decoding with actual kernel SPI, faults and ABI."""
import argparse,hashlib,json,struct,random,subprocess
from collections import Counter
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI
from native_independent_codec import decode
from native_independent_payloads import payloads
from test_native_row_predict_avr import result_bytes
from generate_native_independent_storage import generate
ROOT=Path(__file__).resolve().parents[1]
STATE,CACHE,OUTPUT=0x200,0x240,0x300

def main():
    p=argparse.ArgumentParser();p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();d=hashlib.sha256(raw).hexdigest();assert h is None or d==h,path
        assert bindings.get(str(path),d)==d,path;bindings[str(path)]=d;return raw
    allocation=json.loads(bind(a.layouts/'validation.json'));assert allocation['passed'] and allocation['image_ABI']=='PN54'
    for path,h in allocation['source_bindings'].items():bind(path,h)
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n');bind(stub)
    storage=out/'NativeIndependentStorage.c';storage.write_text(generate());bind(storage)
    shim=out/'io.c';shim.write_text('''#include <uzebox.h>
volatile u8 po_epoch;
volatile u16 independent_io_count,independent_fail_at,independent_bump_at;
volatile u8 independent_bumps;
#define PO_NativeRowStorage_ReadPhysical independent_raw_read
#include "PlayableNativeRows.c"
#undef PO_NativeRowStorage_ReadPhysical
u8 PO_NativeRowStorage_ReadPhysical(u32 at,u8 *to,u8 n){u8 ok=independent_raw_read(at,to,n);++independent_io_count;if(independent_io_count>=independent_bump_at && independent_bumps){++po_epoch;--independent_bumps;}return independent_io_count==independent_fail_at?0:ok;}
''');bind(shim)
    flags=['-mmcu=atmega644','-Os','-mcall-prologues','-flto','-ffunction-sections','-fdata-sections','-DPO_NATIVE_ROW_STORAGE=1','-DPO_T3_CROWD_SLOT_BYTES=704','-DSPIRAM_RELAX_GUARD=1','-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')];compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        h=out/'compat.h';h.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n');bind(h);compat=['-include',str(h)]
    targets=[]
    for kind in ('C','ASM'):
        folder=out/kind;folder.mkdir(exist_ok=True);sources=[storage,ROOT/'src/NativeIndependentReference.c',shim,ROOT/'kernel/spiram.s']
        if kind=='ASM':sources.append(ROOT/'src/NativeIndependentDecode.s')
        objects=[]
        for source in sources:
            bind(source);obj=folder/(source.stem+'.o');extra=['-x','assembler-with-cpp'] if source.suffix=='.s' else compat
            if kind=='ASM' and source.name=='NativeIndependentReference.c':extra=extra+['-DPO_NativeIndependent_Decode=PO_NativeIndependent_DecodeUnused']
            subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(source),'-o',str(obj)],check=True);objects.append(obj)
        elf=folder/'independent.elf';binary=folder/'independent.bin';roots='-Wl,--gc-sections,--relax,-e,PO_NativeDirectMetadata_Init,-u,PO_NativeIndependent_Decode,-u,PO_NativeIndependent_Read,-u,__data_start,-u,__data_end,-u,__bss_end'
        subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-mcall-prologues','-flto','-nostdlib',roots,*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
        subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True);bind(elf);flash=bind(binary).ljust(65536,b'\0');program,symbols=load(elf);targets.append((kind,program,symbols,flash))
    mem=bus=program=symbols=flash=kind=None;event=None;seen=False;maxstack=Counter();rng=random.Random(0x46911001);cases=Counter();digest=hashlib.sha256();timings=[];seeds={};recovered=0
    def put(name,v,n=1):
        at=symbols[name]&65535;mem[at:at+n]=v.to_bytes(n,'little')
    def setup(target,image,state=None):
        nonlocal mem,bus,program,symbols,flash,kind
        kind,program,symbols,flash=target;mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
        ds,de=(symbols[n]&65535 for n in ('__data_start','__data_end'));mem[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
        put('po_epoch',91);bus=CacheSPI(bytearray(image),mem);mem[STATE-1:STATE+29]=b'\xa5'*30;mem[CACHE-1:CACHE+17]=b'\xa5'*18;mem[OUTPUT-1:OUTPUT+17]=b'\xa5'*18
        if state is not None:mem[STATE:STATE+28]=state
    def call(name,args):
        nonlocal seen
        saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(args);final={};guards=bytes(mem[i] for i in (STATE-1,STATE+28,CACHE-1,CACHE+16,OUTPUT-1,OUTPUT+16));before=bytes(mem[OUTPUT:OUTPUT+16])
        def read(at,clock):
            nonlocal seen
            value=bus.read(at,clock)
            if at==0x4e and event and not seen and len(bus.reads)>=event:seen=True;put('po_epoch',92)
            return value
        _,cost,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=saved,registers_out=final,flash=flash,hardware_stack=True,max_steps=1000000,io_read=read,io_write=bus.write)
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little'),(kind,name,'ABI')
        assert guards==bytes(mem[i] for i in (STATE-1,STATE+28,CACHE-1,CACHE+16,OUTPUT-1,OUTPUT+16))
        if name=='PO_NativeIndependent_Decode' and not final[24]:assert bytes(mem[OUTPUT:OUTPUT+16])==before,(kind,'atomic')
        ds,de=(symbols[n]&65535 for n in ('__data_start','__bss_end'))
        writable=set(range(0x20,0x60))|set(range(ds,de))|set(range(STATE,STATE+28))|set(range(CACHE,CACHE+16))|set(range(OUTPUT,OUTPUT+16))|set(range(0xf00,4352))
        assert set(writes)<=writable and set(reads)<=writable,(kind,name,'bounds',sorted(set(writes)-writable),sorted(set(reads)-writable))
        stack=[at for at in writes if at>=0xf00];maxstack[kind]=max(maxstack[kind],4352-min(stack) if stack else 0)
        assert bus.port&16 and bus.pending is None and not bus.stores
        return final[24],cost
    def compare(m,label,at,size,count,index,expected=None,image=None,state_change=None,null=0,fail=0,bump=None,physical_event=None):
        nonlocal event,seen,recovered
        original,states=seeds[m];raw=original if image is None else image;results=[];clocks=[]
        for target,state in zip(targets,states):
            setup(target,raw,state)
            if state_change is not None:i,v=state_change;mem[STATE+i:STATE+i+len(v)]=v
            put('independent_fail_at',fail,2)
            if bump:put('independent_bump_at',bump[0],2);put('independent_bumps',bump[1])
            event=physical_event;seen=False
            args={24:STATE&255,25:STATE>>8,22:at&255,23:at>>8,20:size,18:count,16:index,14:OUTPUT&255,15:OUTPUT>>8}
            if null:lo=(24,14)[null-1];args[lo]=args[lo+1]=0
            ok,cost=call('PO_NativeIndependent_Decode',args);clocks.append(cost)
            n=symbols['independent_io_count']&65535;result=(ok,bytes(mem[STATE:STATE+28]),bytes(mem[CACHE:CACHE+16]),bytes(mem[OUTPUT:OUTPUT+16]),tuple(bus.reads),int.from_bytes(mem[n:n+2],'little'),seen)
            if expected is not None:assert ok==1 and result[3]==expected,(m,label,index,kind,result[3].hex(),expected.hex(),result[1].hex())
            if physical_event:assert seen,(label,'unobserved event')
            event=None;results.append(result)
        assert results[0]==results[1],(sum(cases.values()),m,label,at,size,count,index,state_change,null,fail,bump,[(r[0],r[1].hex(),r[3].hex(),r[5:]) for r in results],next((i for i,(a,b) in enumerate(zip(*results)) if a!=b),None))
        cases[label]+=1;digest.update(repr((m,label,at,size,count,index,state_change,null,fail,bump,physical_event,results[0])).encode())
        if expected is not None:timings.append((m,clocks[0],clocks[1],len(results[0][4])))
        if sum(cases.values())%256==0:print('PASS independent real SPI',sum(cases.values()),label,flush=True)
    corpus=[]
    for item in allocation['cases']:
        m=item['match'];image=bind(a.layouts/f'fight-{m:02}.bin',item['sha256']);layout=json.loads(bind(a.layouts/f'fight-{m:02}.json'));states=[]
        for target in targets:
            setup(target,image);assert call('PO_NativeDirectMetadata_Init',{24:STATE&255,25:STATE>>8,22:CACHE&255,23:CACHE>>8})[0];states.append(bytes(mem[STATE:STATE+28]))
        assert states[0]==states[1];seeds[m]=(image,states)
        meta=layout['native_row_lookup']['segments'][0];stream=image[meta['address']:meta['address']+meta['bytes']]
        for at,size,count in payloads(stream):
            values=decode(stream[20+at:20+at+size],count)
            for index,row in enumerate(values):corpus.append((m,at,size,count,index,result_bytes(row)))
        print('ENUMERATED independent profile',m,'payloads',len(payloads(stream)),flush=True)
    for m,at,size,count,index,expected in corpus:compare(m,'all-selected-rows',at,size,count,index,expected)
    # Malformed/control matrix uses one long Sandman vector and real metadata.
    m,at,size,count,index,expected=max((c for c in corpus if c[0]==11),key=lambda c:(c[2],c[3]));image,states=seeds[m];base=int.from_bytes(states[0][2:6],'little')+20
    for n in (0,1,2,8,9,255):
        for i in (0,1,7,8,255):compare(m,'count-index',at,size,n,i)
    for n in (0,1,count,count+1,size,104,255):compare(m,'payload-size',at,n,count,index)
    for address in (0,at,65535,65534,int.from_bytes(states[0][12:14],'little')-1):compare(m,'logical-range',address,size,count,index)
    for pos in range(size):
        for value in (0,1,8,63,128,255):
            raw=bytearray(image);raw[base+at+pos]=value;compare(m,'payload-byte',at,size,count,index,image=raw)
    for selected in range(count):
        start=image[base+at+selected]
        for value in range(256):
            raw=bytearray(image);raw[base+at+start]=value;compare(m,'record-flags',at,size,count,selected,image=raw)
    for null in (1,2):compare(m,'NULL',at,size,count,index,null=null)
    for offset,values in ((22,(0,1,2)),(26,(0,1,255)),(27,(0,1,2,3,255))):
        for value in values:compare(m,'reader-state',at,size,count,index,state_change=(offset,bytes((value,))))
    for failure in (1,2):compare(m,'provider-failure',at,size,count,index,fail=failure)
    for start in (1,2):
        for n in (1,2,3):compare(m,'epoch-reentry',at,size,count,index,bump=(start,n))
    for event_at in (1,max(1,count//2),count,count+1,count+3):compare(m,'physical-epoch',at,size,count,index,physical_event=event_at)
    for path in (Path(__file__),ROOT/'tools/native_independent_payloads.py',ROOT/'tools/native_independent_codec.py',ROOT/'tools/generate_native_independent_storage.py',ROOT/'src/NativeIndependent.h',ROOT/'src/PunchOutNativeRowStorage.h',ROOT/'src/PunchOutNativeRowPredict.h',ROOT/'src/PlayableNativeRows.c',ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/test_native_row_predict_avr.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,actual_AVR_and_kernel_SPI=True,exact_C_ASM=True,profiles=14,cases=sum(cases.values()),counts=dict(cases),selected_programs=len(corpus),maximum_stack_bytes=dict(maxstack),result_sha256=digest.hexdigest(),valid_case_clocks=timings,field_preparation_executed=False,field469_verified=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS independent decoder',dict(cases),dict(maxstack),digest.hexdigest(),flush=True)
if __name__=='__main__':main()
