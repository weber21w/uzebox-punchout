#!/usr/bin/env python3
"""Exact original C/ASM lookup with real NR52 images and real AVR/kernel SPI."""
import argparse,hashlib,json,random,struct,subprocess
from collections import Counter
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI
from test_native_direct_metadata import queries
ROOT=Path(__file__).resolve().parents[1]
STATE,CACHE,KEY,FG,OUTPUT=0x200,0x240,0x280,0x300,0x600

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    alloc=json.loads(bind(ROOT/'build/native-field-reuse-allocated-v106/validation.json'));assert alloc['passed']
    for path,h in alloc['source_bindings'].items():bind(path,h)
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n');bind(stub)
    shim=out/'io.c';shim.write_text('''#include <uzebox.h>
volatile u8 po_epoch;
volatile u16 lookup_io_count,lookup_fail_at;
#define PO_NativeRowStorage_ReadPhysical lookup_raw_read
#include "PlayableNativeRows.c"
#undef PO_NativeRowStorage_ReadPhysical
u8 PO_NativeRowStorage_ReadPhysical(u32 at,u8 *to,u8 n){u8 ok=lookup_raw_read(at,to,n);++lookup_io_count;return lookup_io_count==lookup_fail_at?0:ok;}
''');bind(shim)
    flags=['-mmcu=atmega644','-Os','-mcall-prologues','-flto','-ffunction-sections','-fdata-sections','-DPO_T3_CROWD_SLOT_BYTES=704','-DPO_NATIVE_ROW_STORAGE=1','-DSPIRAM_RELAX_GUARD=1','-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')];compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        h=out/'compat.h';h.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n');bind(h);compat=['-include',str(h)]
    targets=[]
    for kind in ('C','ASM'):
        folder=out/kind;folder.mkdir(exist_ok=True);sources=[ROOT/'src/PunchOutNativeRowStorage.c',ROOT/'kernel/spiram.s',shim]
        sources+=([ROOT/'src/NativeRowLookup.s'] if kind=='ASM' else [ROOT/'src/PunchOutNativeRowLookup.c',ROOT/'src/PunchOutNativeRowExtended.c'])
        objs=[]
        for source in sources:
            bind(source);obj=folder/(source.stem+'.o');extra=['-x','assembler-with-cpp'] if source.suffix=='.s' else compat
            subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(source),'-o',str(obj)],check=True);objs.append(obj)
        elf=folder/'lookup.elf';binary=folder/'lookup.bin';roots='-Wl,--gc-sections,--relax,-e,PO_NativeDirectMetadata_Init,-u,PO_NativeRowLookup_Find,-u,PO_NativeRowExtended_Find,-u,__data_start,-u,__data_end,-u,__bss_end'
        subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-flto','-mcall-prologues','-nostdlib',roots,*map(str,objs),'-lc','-lgcc','-o',str(elf)],check=True)
        subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True);bind(elf);flash=bind(binary).ljust(65536,b'\0');program,symbols=load(elf);targets.append((kind,program,symbols,flash))
    mem=bus=None;clock=0;fault=None;fault_seen=False;maxstack=Counter();rng=random.Random(0x46910801);calls=Counter()
    def put(name,value,n=1):
        at=symbols[name]&65535;mem[at:at+n]=value.to_bytes(n,'little')
    def initial(target,image):
        nonlocal kind,program,symbols,flash,mem,bus,clock
        kind,program,symbols,flash=target;mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
        ds,de=(symbols[n]&65535 for n in ('__data_start','__data_end'));mem[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
        bus=CacheSPI(bytearray(image),mem);clock=0;put('po_epoch',91)
    kind=program=symbols=flash=None
    def call(name,args):
        nonlocal clock,fault_seen
        saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(args);final={};origin=clock
        def read(at,t):
            nonlocal fault_seen
            v=bus.read(at,origin+t)
            if at==0x4e and fault and not fault_seen and len(bus.reads)>=fault:
                fault_seen=True;put('po_epoch',92)
            return v
        before_key=bytes(mem[KEY:KEY+7]);before_fg=bytes(mem[FG:FG+512]);before_output=bytes(mem[OUTPUT:OUTPUT+7]);edges=bytes(mem[p] for p in (STATE-1,STATE+28,CACHE-1,CACHE+16,OUTPUT-1,OUTPUT+7))
        _,cost,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=saved,registers_out=final,flash=flash,hardware_stack=True,max_steps=2000000,io_read=read,io_write=lambda at,v,t:bus.write(at,v,origin+t))
        clock+=cost+32;calls[kind]+=1
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little'),(kind,name,'ABI')
        assert bytes(mem[KEY:KEY+7])==before_key and bytes(mem[FG:FG+512])==before_fg
        assert edges==bytes(mem[p] for p in (STATE-1,STATE+28,CACHE-1,CACHE+16,OUTPUT-1,OUTPUT+7))
        if name!='PO_NativeDirectMetadata_Init' and not final[24]:assert bytes(mem[OUTPUT:OUTPUT+7])==before_output,(kind,'atomic')
        ds,de=(symbols[n]&65535 for n in ('__data_start','__bss_end'))
        writable=set(range(0x20,0x60))|set(range(ds,de))|set(range(STATE,STATE+28))|set(range(CACHE,CACHE+16))|set(range(OUTPUT,OUTPUT+7))|set(range(0xf00,4352))
        assert set(writes)<=writable,(kind,name,'write bounds',sorted(set(writes)-writable))
        assert set(reads)<=(writable|set(range(KEY,KEY+7))|set(range(FG,FG+512))),(kind,name,'read bounds',sorted(set(reads)-writable-set(range(KEY,KEY+7))-set(range(FG,FG+512))))
        stack=[at for at in writes if at>=0xf00];maxstack[kind]=max(maxstack[kind],4352-min(stack) if stack else 0)
        assert bus.port&16 and bus.pending is None and not bus.stores
        return final[24],cost
    def invoke(name,key,fg,length=None,null=0):
        mem[KEY:KEY+7]=key;mem[FG:FG+512]=b'\xa5'*512;mem[FG:FG+len(fg)]=fg
        n=len(fg) if length is None else length
        args={24:STATE&255,25:STATE>>8,22:KEY&255,23:KEY>>8,20:FG&255,21:FG>>8,18:n&255,19:n>>8,16:OUTPUT&255,17:OUTPUT>>8}
        if null:lo=(24,22,20,16)[null-1];args[lo]=args[lo+1]=0
        return call('PO_NativeRow'+name+'_Find',args)
    cases=[];counts=Counter();digest=hashlib.sha256();seeds={};costs=[]
    def compare(match,label,key,fg=b'',method='Extended',image=None,state_change=None,length=None,null=0,io_fail=0,event=None):
        nonlocal fault,fault_seen
        raw,states=seeds[match];raw=raw if image is None else image;results=[];clocks=[]
        for target,st in zip(targets,states):
            initial(target,raw);mem[STATE:STATE+28]=st;mem[CACHE-1:CACHE+17]=b'\xa5'*18;mem[OUTPUT-1:OUTPUT+8]=b'\xa5'*9
            if state_change is not None:i,v=state_change;mem[STATE+i:STATE+i+len(v)]=v
            put('lookup_fail_at',io_fail,2);fault=event;fault_seen=False
            ok,cost=invoke(method,key,fg,length,null);clocks.append(cost)
            at=symbols['lookup_io_count']&65535
            results.append((ok,bytes(mem[STATE:STATE+28]),bytes(mem[CACHE:CACHE+16]),bytes(mem[OUTPUT:OUTPUT+7]),tuple(bus.reads),int.from_bytes(mem[at:at+2],'little'),fault_seen))
        assert results[0]==results[1],(len(cases),match,label,key.hex(),fg.hex(),state_change,length,null,[(r[0],r[1].hex(),r[3].hex(),r[5:]) for r in results],next((i for i,(a,b) in enumerate(zip(*results)) if a!=b),None))
        assert not event or fault_seen,(label,'event not observed')
        if io_fail:
            observed=results[0][5]>=io_fail
            if label=='provider-failure':assert observed and not results[0][0] and results[0][1][27]==2,(label,io_fail,results[0][5])
            else:assert label=='provider-beyond-end' and not observed,(label,io_fail)
        counts[label]+=1;cases.append((match,label));digest.update(repr((match,label,key,fg,state_change,length,null,io_fail,event,results[0])).encode());costs.append((label,*clocks))
        if len(cases)%128==0:print('PASS row lookup C/ASM',len(cases),label,flush=True)
        fault=None
        return results[0]
    for item in alloc['cases']:
        m=item['match'];raw=bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{m:02}.bin',item['sha256']);layout=json.loads(bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{m:02}.json'));states=[]
        for target in targets:
            initial(target,raw);mem[STATE-1:STATE+29]=b'\xa5'*30;mem[CACHE-1:CACHE+17]=b'\xa5'*18;mem[OUTPUT-1:OUTPUT+8]=b'\xa5'*9
            assert call('PO_NativeDirectMetadata_Init',{24:STATE&255,25:STATE>>8,22:CACHE&255,23:CACHE>>8})[0]
            states.append(bytes(mem[STATE:STATE+28]))
        assert states[0]==states[1];seeds[m]=(raw,states)
        stream=b''.join(raw[s['address']:s['address']+s['bytes']] for s in layout['native_row_lookup']['segments'])
        qs=queries(stream);sample=rng.sample(qs,min(64,len(qs)))
        for key,fg in sample:
            for method in ('Lookup','Extended'):compare(m,'allocated-query',key,fg,method)
        for gid in (215,229,243):
            for fine in range(8):
                key=struct.pack('<HHBBB',gid,0,fine,11,0);compare(m,'extended-solo',key)
                for attr,x in ((0,96),(32,96),(0,16),(0,239)):
                    fg=bytes((m,176,0,1,0,attr,x));compare(m,'extended-occlusion',key,fg)
        print('PASS original allocated lookup profile',m,flush=True)
    # Construct a complete semantic table in one actual NR52 segment. The
    # original initialized reader/directory/bank layout still supplies every byte.
    m=11;raw,states=seeds[m];layout=json.loads((ROOT/f'build/native-field-reuse-allocated-v106/fight-{m:02}.json').read_text());segments=layout['native_row_lookup']['segments'];assert len(segments)==1
    start=segments[0]['address']+20;synthetic=bytearray(raw);logical=bytearray(1400)
    classes=int.from_bytes(states[0][14:16],'little');dictionary=int.from_bytes(states[0][16:18],'little');widths=2*(classes+1)
    struct.pack_into('<H',logical,2,800);logical[widths+1]=0x42;logical[widths+2]=0x82
    logical[800:808]=bytes((1,2,9,5))+struct.pack('<HH',1000,1100)
    logical[1000:1006]=bytes((0xc3,255,0,17,18,19))
    logical[1100:1108]=bytes((1,1,11,255,3,20,21,22))
    struct.pack_into('<H',logical,dictionary+2,1200);logical[1200:1207]=bytes((6,176,0,1,0,0,100))
    synthetic[start:start+len(logical)]=logical;synthetic[start-2]=1;synthetic=bytes(synthetic)
    # This fixture has one real dictionary entry; initialize from its header,
    # rather than reusing Sandman's zero-key reader state. Require exact hits.
    structured_states=[]
    for target in targets:
        initial(target,synthetic);mem[STATE-1:STATE+29]=b'\xa5'*30;mem[CACHE-1:CACHE+17]=b'\xa5'*18;mem[OUTPUT-1:OUTPUT+8]=b'\xa5'*9
        assert call('PO_NativeDirectMetadata_Init',{24:STATE&255,25:STATE>>8,22:CACHE&255,23:CACHE>>8})[0]
        structured_states.append(bytes(mem[STATE:STATE+28]))
    assert structured_states[0]==structured_states[1] and structured_states[0][24]==1
    seeds[11]=(synthetic,structured_states)
    key=struct.pack('<HHBBB',1,2,0,11,16);foreground=bytes((11,176,0,1,0,0,100))
    structured=compare(11,'structured-valid',key,foreground,image=synthetic)
    assert structured[0]==1 and not structured[1][27] and structured[3]==struct.pack('<H5B',1105,3,8,0,255,0)
    vector=compare(11,'structured-vector',key,image=synthetic)
    assert vector[0]==1 and not vector[1][27] and vector[3]==struct.pack('<H5B',1003,3,8,0,255,0)
    other_fg=bytearray(foreground);other_fg[3]^=1
    fallback=compare(11,'structured-exception-fallback',key,other_fg,image=synthetic)
    assert fallback[0]==1 and not fallback[1][27] and fallback[3]==vector[3]
    blank_image=bytearray(synthetic);blank_image[start+2:start+4]=b'\xff\xff'
    blank=compare(11,'structured-blank',struct.pack('<HHBBB',1,0,3,11,0),image=blank_image)
    assert blank[0]==1 and not blank[1][27] and blank[3]==struct.pack('<H5B',0,0,8,3,255,1)
    locations=[2,3,widths,widths+1,widths+2,*range(800,808),*range(1000,1006),*range(1100,1108),dictionary+2,dictionary+3,*range(1200,1207)]
    for pos in locations:
        for value in (0,1,2,7,63,128,254,255):
            image=bytearray(synthetic);image[start+pos]=value;compare(11,'structured-byte',key,foreground,image=image)
    for flags in range(256):
        image=bytearray(synthetic);image[start+802]=flags;compare(11,'entry-flags',key,foreground,image=image)
    for fine in range(256):compare(11,'fine-boundary',key[:4]+bytes((fine,))+key[5:],foreground,image=synthetic)
    for mac,ref,mo,ro in ((0,0,0,0),(0,2,0,32),(1,0,11,0),(1,2,9,0),(1,2,16,7),(214,0,11,0),(215,0,11,0),(243,0,11,0),(244,0,11,0),(65535,0,11,0),(1,215,11,16)):
        k=struct.pack('<HHBBB',mac,ref,0,mo,ro)
        for method in ('Lookup','Extended'):compare(11,'actor-boundary',k,foreground,method,image=synthetic)
    for n in (0,1,2,6,7,8,12,252,257,302,307,308,512,65535):compare(11,'foreground-length',key,foreground,image=synthetic,length=n)
    for pos in range(7):
        for v in (0,8,9,31,32,239,240,255):
            fg=bytearray(foreground);fg[pos]=v;compare(11,'foreground-byte',key,fg,image=synthetic)
    for null in range(1,5):compare(11,'NULL-argument',key,foreground,image=synthetic,null=null)
    for offset,values in ((26,(0,1,255)),(27,(0,1,2,3,255))):
        for value in values:compare(11,'reader-state',key,foreground,image=synthetic,state_change=(offset,bytes((value,))))
    for at in range(1,structured[5]+6):compare(11,'provider-failure' if at<=structured[5] else 'provider-beyond-end',key,foreground,image=synthetic,io_fail=at)
    for at in (1,8,16,17,32,48,64):compare(11,'epoch-retry',key,foreground,image=synthetic,event=at)
    for path in (Path(__file__),ROOT/'src/PunchOutNativeRowStorage.h',ROOT/'src/PunchOutNativeRowLookup.h',ROOT/'src/PunchOutNativeRowExtended.h',ROOT/'src/PlayableNativeRows.c',ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/test_native_direct_metadata.py',ROOT/'tools/avr_tools.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    report=dict(passed=True,component_only=True,ship_eligible=False,actual_AVR_kernel_SPI=True,exact_original_C_lookup_and_extended=True,profiles=14,cases=len(cases),counts=dict(counts),maximum_stack_bytes=dict(maxstack),calls=dict(calls),case_clocks=costs,result_sha256=digest.hexdigest(),full_renderer_executed=False,field469_verified=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS exact row lookup',len(cases),'cases',dict(maxstack),digest.hexdigest(),flush=True)
if __name__=='__main__':main()
