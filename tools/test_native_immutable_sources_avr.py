#!/usr/bin/env python3
"""Real AVR/SPI IR54 initialization and exact assembly source address proofs."""
import argparse,hashlib,json,random,struct,subprocess
from collections import Counter
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI
from allocate_native_row_memo import crc16
ROOT=Path(__file__).resolve().parents[1]
STATE,OUTPUT=0x200,0x280

def main():
    p=argparse.ArgumentParser();p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    alloc=json.loads(bind(a.layouts/'validation.json'));assert alloc['passed'] and alloc['image_ABI']=='PN54'
    for path,h in alloc['source_bindings'].items():bind(path,h)
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n');bind(stub)
    shim=out/'io.c';shim.write_text('''#include <uzebox.h>
volatile u8 po_epoch,po_native_prepare_open,immutable_fail_at,immutable_read_count;
#define PO_NativeSourceCache_Read immutable_raw_read
#include "PlayableNativeSourceCache.c"
#undef PO_NativeSourceCache_Read
u8 PO_NativeSourceCache_Read(u32 at,u8 *to,u8 n){u8 ok=immutable_raw_read(at,to,n);++immutable_read_count;return immutable_read_count==immutable_fail_at?0:ok;}
''');bind(shim)
    flags=['-mmcu=atmega644','-Os','-mcall-prologues','-flto','-ffunction-sections','-fdata-sections','-DPO_NATIVE_ROW_STORAGE=1','-DSPIRAM_RELAX_GUARD=1','-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')];compat=[]
    compiler=subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).strip()
    if int(compiler.split('.')[0])>=16:
        h=out/'compat.h';h.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n');bind(h);compat=['-include',str(h)]
    targets=[]
    for kind in ('C','ASM'):
        folder=out/kind;folder.mkdir(exist_ok=True);sources=[ROOT/'src/NativeImmutableSources.c',shim,ROOT/'kernel/spiram.s']
        if kind=='ASM':sources.append(ROOT/'src/NativeImmutableAddress.s')
        objects=[]
        for source in sources:
            bind(source);obj=folder/(source.stem+'.o');extra=['-x','assembler-with-cpp'] if source.suffix=='.s' else compat
            if kind=='ASM' and source.name=='NativeImmutableSources.c':extra=extra+['-DPO_NativeImmutableSources_Address=PO_NativeImmutableSources_AddressUnused']
            subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(source),'-o',str(obj)],check=True);objects.append(obj)
        elf=folder/'immutable.elf';binary=folder/'immutable.bin';roots='-Wl,--gc-sections,--relax,-e,PO_NativeImmutableSources_Init,-u,PO_NativeImmutableSources_Address,-u,__data_start,-u,__data_end,-u,__bss_end'
        subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-mcall-prologues','-flto','-nostdlib',roots,*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
        subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True);bind(elf);flash=bind(binary).ljust(65536,b'\0');program,symbols=load(elf);targets.append((kind,program,symbols,flash))
    images={};layouts={};states={};counts=Counter();stack=Counter();digest=hashlib.sha256();rowdigest=hashlib.sha256();timings=[];rng=random.Random(0x46911054)
    def execute(target,image,name,args,state=None,opened=1,fail=0,event=None):
        kind,program,symbols,flash=target;mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
        ds,de=(symbols[n]&65535 for n in ('__data_start','__data_end'));mem[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
        def put(n,v):mem[symbols[n]&65535]=v
        put('po_epoch',91);put('po_native_prepare_open',opened);put('immutable_fail_at',fail)
        mem[STATE-1:STATE+51]=b'\xa5'*52;mem[OUTPUT-1:OUTPUT+5]=b'\xa5'*6
        if state is not None:mem[STATE:STATE+50]=state
        bus=CacheSPI(bytearray(image),mem);seen=False
        def read(at,t):
            nonlocal seen
            value=bus.read(at,t)
            if at==0x4e and event and not seen and len(bus.reads)>=event[0]:
                seen=True;put('po_epoch',92) if event[1]=='epoch' else put('po_native_prepare_open',0)
            return value
        saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(args);final={};before=bytes(mem[STATE:STATE+50]);beforeout=bytes(mem[OUTPUT:OUTPUT+4])
        _,clock,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=saved,registers_out=final,flash=flash,hardware_stack=True,max_steps=1000000,io_read=read,io_write=bus.write)
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little'),(kind,name,'ABI')
        ok=final[24];after=bytes(mem[STATE:STATE+50]);afterout=bytes(mem[OUTPUT:OUTPUT+4])
        assert bytes(mem[x] for x in (STATE-1,STATE+50,OUTPUT-1,OUTPUT+4))==b'\xa5'*4
        if name.endswith('_Address'):assert before==after
        else:assert afterout==beforeout
        if not ok:assert before==after and beforeout==afterout,(kind,name,'atomic')
        allowed=set(range(0x20,0x60))|set(range(ds,symbols['__bss_end']&65535))|set(range(STATE,STATE+50))|set(range(OUTPUT,OUTPUT+4))|set(range(0xd00,4352))
        assert set(writes)<=allowed and set(reads)<=allowed,(kind,name,'bounds',sorted(set(writes)-allowed),sorted(set(reads)-allowed))
        used=[x for x in writes if x>=0xd00];key=kind+('_address' if name.endswith('_Address') else '_init');stack[key]=max(stack[key],4352-min(used) if used else 0)
        assert not bus.stores and bus.port&16 and bus.pending is None
        if event:assert seen,('unobserved event',event)
        if name.endswith('_Address'):assert not bus.reads
        return (ok,after,afterout,tuple(bus.reads)),clock
    def compare(label,m=11,image=None,state=None,id=None,expected=None,opened=1,fail=0,event=None,null=0):
        name='PO_NativeImmutableSources_Init' if id is None else 'PO_NativeImmutableSources_Address';results=[];clocks=[]
        args={24:STATE&255,25:STATE>>8}
        if id is not None:args.update({20:id&255,21:(id>>8)&255,22:(id>>16)&255,23:(id>>24)&255,18:OUTPUT&255,19:OUTPUT>>8})
        if null:args[24 if null==1 else 18]=args[25 if null==1 else 19]=0
        for target in targets:
            result,clock=execute(target,images[m] if image is None else image,name,args,state,opened,fail,event);results.append(result);clocks.append(clock)
        assert results[0]==results[1],(label,m,id,[(r[0],r[1].hex(),r[2].hex(),len(r[3])) for r in results])
        if expected is not None:
            assert results[0][0]==bool(expected),(label,m,id,results[0][0],expected)
            if isinstance(expected,bytes):assert (results[0][1] if id is None else results[0][2])==expected,(label,m,id,'expected value',results[0][1].hex(),expected.hex())
        digest.update(repr((label,m,id,results[0])).encode());counts[label]+=1
        if label=='all-source-IDs':timings.append((m,*clocks))
        if sum(counts.values())%1024==0:print('PASS immutable',sum(counts.values()),label,flush=True)
        return results[0]
    for c in alloc['cases']:
        m=c['match'];images[m]=bind(a.layouts/f'fight-{m:02}.bin',c['sha256']);layouts[m]=json.loads(bind(a.layouts/f'fight-{m:02}.json'));v=layouts[m]['immutable_sources'];raw=images[m]
        expected=struct.pack('<HHIHHIIHBBBB',v['rows'],v['zero_ID'],v['zero_address'],int.from_bytes(raw[31249:31251],'little'),int.from_bytes(raw[31252:31254],'little'),int.from_bytes(raw[31255:31258],'little'),layouts[m]['native_row_lookup']['segments'][0]['address'],layouts[m]['native_row_lookup']['stream_bytes'],m,len(v['segments']),91,1)
        for s in v['segments']:expected+=struct.pack('<HHI',s['first_ID'],s['rows'],s['address'])
        expected+=bytes(50-len(expected));assert len(expected)==50
        result=compare('initialize',m,expected=expected);states[m]=result[1]
        for i in range(v['rows']):
            s=next(s for s in v['segments'] if s['first_ID']<=i<s['first_ID']+s['rows']);at=s['address']+(i-s['first_ID'])*22
            compare('all-source-IDs',m,state=states[m],id=i,expected=struct.pack('<I',at));rowdigest.update(bytes((m,))+struct.pack('<H',i)+raw[at:at+22])
        for i in (v['rows'],v['rows']+1,32767,32768,65535,65536,0x7fffffff,0xffffffff):compare('invalid-ID',m,state=states[m],id=i,expected=False)
    assert rowdigest.hexdigest()=='ae3315a0471e1952e0554c26aea01f902dbf29efaa8dc85bf8a5b4135e620838'
    m=11;v=layouts[m]['immutable_sources'];directory=v['directory'];image=images[m];seed=states[m];total=204
    for block,n in ((32768,4),(31669,15),(directory,64),(31630,14),(31232,30),(31264,11),(v['zero_address'],22)):
        for pos in range(n):
            for mask in (1,128):
                raw=bytearray(image);raw[block+pos]^=mask;compare('raw-byte-corruption',image=raw)
    # Checksum-correct structural faults must fail, rather than relying on CRC failure.
    mutations=[(0,b'XX'),(4,b'\0'),(5,b'\0'),(6,b'\0'),(6,b'\4'),(7,b'\1'),(8,b'\0\0'),(10,b'\xff\xff\1'),(13,b'\0\0'),(15,b'\xff\x7f'),(25,b'\1\0'),(27,b'\0\0'),(27,b'\xff\x7f'),(29,b'\xff\xff\1'),(29,(65536+int.from_bytes(image[31249:31251],'little')).to_bytes(3,'little')),(46,b'\1')]
    for pos,value in mutations:
        raw=bytearray(image);raw[directory+pos:directory+pos+len(value)]=value;raw[directory+62:directory+64]=struct.pack('<H',crc16(raw[directory:directory+62]));compare('valid-CRC-invalid-directory',image=raw,expected=False)
    for fail in range(1,9):compare('provider-failure',fail=fail,expected=False)
    for event_at in (1,14,28,29,43,44,75,107,108,141,182,204):
        for event_kind in ('epoch','close'):compare('physical-admission',event=(event_at,event_kind),expected=False)
    compare('closed',opened=0,expected=False);compare('NULL-init',null=1,expected=False)
    for null in (1,2):compare('NULL-address',state=seed,id=0,null=null,expected=False)
    # Deterministic state fuzz preserves public atomicity/range even if a caller
    # violates immutable-state ownership. Semantics remain C/ASM identical.
    for n in range(2048):
        raw=bytearray(seed)
        for _ in range(rng.randrange(1,5)):raw[rng.randrange(50)]=rng.randrange(256)
        i=rng.choice((0,1,v['rows']-1,v['rows'],65535,rng.randrange(32768)))
        compare('state-fuzz',state=bytes(raw),id=i)
    for off in range(50):
        for value in (0,1,2,3,255):
            raw=bytearray(seed);raw[off]=value;compare('state-boundary',state=bytes(raw),id=0)
    for path in (Path(__file__),ROOT/'src/NativeImmutableSources.h',ROOT/'src/PlayableNativeSourceCache.c',ROOT/'tools/allocate_native_row_memo.py',ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,compiler=compiler,actual_AVR_and_kernel_SPI=True,profiles=14,counts=dict(counts),exact_C_ASM=True,all_source_IDs_and_graphics_bytes_exact=True,row_digest=rowdigest.hexdigest(),result_sha256=digest.hexdigest(),maximum_stack_bytes=dict(stack),address_clocks=timings,no_runtime_source_reads_or_writes=True,field_preparation_executed=False,field469_verified=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS immutable sources',dict(counts),dict(stack),digest.hexdigest(),flush=True)
if __name__=='__main__':main()
