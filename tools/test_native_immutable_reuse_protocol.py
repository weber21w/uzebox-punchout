#!/usr/bin/env python3
"""Execute IF01 namespaces, snapshot comparison and interruption on real AVR code."""
import argparse,hashlib,json,random,struct
from collections import Counter
from pathlib import Path
from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI
ROOT=Path(__file__).resolve().parents[1]
CATALOG,CACHE,CFG,OAM,WORK,FIELD=0x200,0x280,0x300,0x400,0x600,0x800
SPANS=((CATALOG,50),(CACHE,34),(CFG,32),(OAM,256),(WORK,448),(FIELD,4))
def crc(raw):
    value=65535
    for b in raw:
        value^=b<<8
        for _ in range(8):value=((value<<1)^0x1021 if value&32768 else value<<1)&65535
    return value
def dirty(old,new,old_shadow,new_shadow,old_top,new_top,old_bottom,new_bottom,height):
    result=bytearray(18)
    def mark(first,end):
        for y in range(max(first,80),min(end,224)):result[(y-80)>>3]|=1<<((y-80)&7)
    for i in range(0,256,4):
        if old[i:i+4]!=new[i:i+4]:mark(old[i]+1,old[i]+1+height);mark(new[i]+1,new[i]+1+height)
    for i,(a,b) in enumerate(zip(old_shadow,new_shadow)):
        if a==b:continue
        if i<80:band=11+i//5
        elif i<85 or 197<=i<200:band=27
        elif i<95:continue
        elif i<197:band=17+(i-95)//17
        elif i<203:mark(136,160);continue
        else:band=24
        mark(band*8,band*8+8)
    def view(o,t,b,y):return t if y<o+2 else (t&248)|(b&7) if y==o+2 else b
    for y in range(80,224):
        if view(old[0],old_top,old_bottom,y)!=view(new[0],new_top,new_bottom,y):mark(y,y+1)
    return bytes(result)
def main():
    p=argparse.ArgumentParser();p.add_argument('--prepared',required=True,type=Path);p.add_argument('--layouts',required=True,type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--random-cases',type=int,default=256);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=True,parents=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path),actual)==actual,path;bindings[str(path)]=actual;return raw
    build=json.loads(bind(a.prepared/'validation.json'));assert build['passed']
    for path,h in build['source_bindings'].items():bind(path,h)
    elf=a.prepared/'renderer.elf';program,symbols=load(elf);bind(elf);flash=bind(a.prepared/'renderer.bin').ljust(65536,b'\0')
    ds,de,bss=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'));rng=random.Random(0x46911302);counts=Counter();digest=hashlib.sha256();mem=bus=None;clock=0;fault=None;fault_seen=False;peak=0;clocks={};images={};layouts={}
    def put(name,value):mem[symbols[name]&65535]=value
    def restore(state,image):
        nonlocal mem,bus,clock
        mem=bytearray(state);bus=CacheSPI(bytearray(image),mem);clock=0
    def call(name,args,label):
        nonlocal clock,fault_seen,peak
        registers={r:rng.randrange(256) for r in (*range(2,18),28,29)};registers.update(args);final={};origin=clock;catalog=bytes(mem[CATALOG:CATALOG+50]);inputs=bytes(mem[CFG:CFG+32])+bytes(mem[OAM:OAM+256])
        def inject():
            nonlocal fault_seen
            if fault and not fault_seen:
                kind,position,event=fault;n=len(bus.reads) if kind=='read' else len(bus.stores)
                if n>=position:
                    fault_seen=True
                    if event=='epoch':put('po_epoch',(mem[symbols['po_epoch']&65535]+1)&255)
                    elif event=='close':put('po_native_prepare_open',0)
                    else:put('po_native_source_front',0)
        def read(at,t):v=bus.read(at,origin+t);inject();return v
        def write(at,v,t):bus.write(at,v,origin+t);inject()
        _,cost,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=registers,registers_out=final,flash=flash,hardware_stack=True,max_steps=1000000,io_read=read,io_write=write)
        clock+=cost+32;assert final[1]==0 and all(final[r]==registers[r] for r in (*range(2,18),28,29)),(label,'ABI')
        assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little')
        allowed=set(range(0x20,0x60))|set(range(ds,bss))|set(range(0xd00,4352))
        for at,n in SPANS:allowed.update(range(at,at+n));assert mem[at-1]==mem[at+n]==165,(label,'guard',at)
        assert set(reads)<=allowed and set(writes)<=allowed,(label,'bounds',sorted(set(writes)-allowed),sorted(set(reads)-allowed))
        assert catalog==bytes(mem[CATALOG:CATALOG+50]) and inputs==bytes(mem[CFG:CFG+32])+bytes(mem[OAM:OAM+256]),(label,'input mutation')
        assert bus.pending is None and bus.pending_store is None and bus.port&16
        stack=[at for at in writes if at>=0xd00];peak=max(peak,4352-min(stack) if stack else 0)
        counts[label]+=1;clocks.setdefault(label,[]).append(cost);digest.update(label.encode()+bytes((final[24],))+mem[CACHE:CACHE+34]+mem[FIELD:FIELD+4]+bytes(bus.image[base:base+1664]))
        return final[24]
    def args(*pointers):
        registers={}
        for at,pointer in zip((24,22,20,18,16,14),pointers):registers[at]=pointer&255;registers[at+1]=pointer>>8
        return registers
    init=args(CACHE,CATALOG,0x1234);probe=args(CACHE,CFG,OAM,WORK,FIELD);commit=args(CACHE,CFG,OAM,WORK+398,FIELD,WORK)
    warm_states=[]
    for m in range(14):
        image=bytearray(bind(a.layouts/f'fight-{m:02}.bin'));layout=json.loads(bind(a.layouts/f'fight-{m:02}.json'));images[m]=bytes(image);layouts[m]=layout;v=layout['immutable_sources'];base=next(r['address'] for r in layout['regions'] if r['name']=='native_field_reuse')
        front=int.from_bytes(image[31249:31251],'little');back=int.from_bytes(image[31252:31254],'little');meta=layout['native_row_lookup']['segments'][0]['address']
        source=struct.pack('<HHIHHIIHBBBB',v['rows'],v['zero_ID'],v['zero_address'],front,back,int.from_bytes(image[31255:31258],'little'),meta,layout['native_row_lookup']['stream_bytes'],m,len(v['segments']),91,1)
        for s in v['segments']:source+=struct.pack('<HHI',s['first_ID'],s['rows'],s['address'])
        source+=bytes(50-len(source));cfg=bytearray((m,16,23,1,175,176,0,0x34,0x12,0,48,0))
        cfg+=struct.pack('<4H',front,v['rows'],v['zero_ID'],0x1234)+meta.to_bytes(3,'little')+layout['native_row_lookup']['stream_bytes'].to_bytes(2,'little')+v['zero_address'].to_bytes(3,'little')+bytes((1,0,0,0));assert len(cfg)==32
        boot=bytearray(65536);boot[0x5d:0x5f]=(4351).to_bytes(2,'little');boot[0x22]=0xb5;boot[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
        for at,n in SPANS:boot[at-1:at+n+1]=b'\xa5'*(n+2)
        boot[CATALOG:CATALOG+50]=source;boot[CFG:CFG+32]=cfg
        oam=bytearray(rng.randbytes(256))
        for i in range(0,256,4):oam[i]=rng.randrange(256)
        boot[OAM:OAM+256]=oam;image[7962:8173]=rng.randbytes(211);restore(boot,image)
        put('po_epoch',91);put('po_native_prepare_open',1);put('po_native_source_front',1)
        initial=(bytes(mem),bytes(bus.image))
        assert call('PO_NativeImmutableReuse_Init',init,'init') and len(bus.stores)==10
        assert call('PO_NativeImmutableReuse_Probe',probe,'cold')==1 and mem[CACHE+16:CACHE+34]==b'\xff'*18
        assert call('PO_NativeImmutableReuse_Invalidate',args(CACHE),'invalidate')
        latch=rng.randbytes(30);mem[WORK+398:WORK+428]=latch;mem[FIELD:FIELD+4]=struct.pack('<HBB',front,21,0)
        assert call('PO_NativeImmutableReuse_Commit',commit,'commit');assert bytes(bus.image[base+512:base+542])==latch
        assert bytes(mem[WORK+398:WORK+428])==latch and len(bus.stores)==549
        before=len(bus.stores);assert call('PO_NativeImmutableReuse_Probe',probe,'hit')==2 and len(bus.stores)==before and mem[CACHE+16:CACHE+34]==bytes(18)
        warm=(bytes(mem),bytes(bus.image));warm_states.append((base,warm))
        # CRC-correct forgeries must not redirect writes into pixel assets or
        # commands. These cases test functional integrity, not cryptography.
        for index in (0,4,5,6,7,8,11,13,15,16,19,23):
            restore(*initial);directory=bytearray(bus.image[130464:130488]);directory[index]^=1;directory[21:23]=crc(directory[:21]).to_bytes(2,'little');bus.image[130464:130488]=directory
            before=bytes(mem[CACHE:CACHE+34]);assert not call('PO_NativeImmutableReuse_Init',init,'forged-directory') and not bus.stores and mem[CACHE:CACHE+34]==before
        restore(*initial);directory=bytearray(bus.image[130464:130488]);directory[8:11]=(65536+front).to_bytes(3,'little');directory[16:19]=bytes(b^255 for b in directory[8:11]);directory[21:23]=crc(directory[:21]).to_bytes(2,'little');bus.image[130464:130488]=directory
        assert not call('PO_NativeImmutableReuse_Init',init,'forged-canonical-pointer') and not bus.stores
        for offset in (0,1,2,3,6,7,8,9,10,11,12,14,16,18,20,23,25,28,29):
            restore(*warm);mem[CFG+offset]^=1
            assert call('PO_NativeImmutableReuse_Probe',probe,'changed-namespace') in (0,1) and not bus.stores
        print('PASS IF01 protocol profile',m,flush=True)
    for i in range(a.random_cases):
        m=i%14;base,warm=warm_states[m];restore(*warm)
        old=bytes(mem[OAM:OAM+256]);shadow=bytes(bus.image[7962:8173]);ot,ob=mem[CFG+4:CFG+6]
        for _ in range(1+i%7):
            if rng.randrange(2):mem[OAM+rng.randrange(256)]^=rng.randrange(1,256)
            else:bus.image[7962+rng.randrange(211)]^=rng.randrange(1,256)
        if i%3==0:mem[CFG+4]=rng.randrange(256)
        if i%5==0:mem[CFG+5]=rng.randrange(256)
        expected=dirty(old,bytes(mem[OAM:OAM+256]),shadow,bytes(bus.image[7962:8173]),ot,mem[CFG+4],ob,mem[CFG+5],mem[CFG+1])
        assert call('PO_NativeImmutableReuse_Probe',probe,'seeded-dirty')==3 and bytes(mem[CACHE+16:CACHE+34])==expected and not bus.stores,(i,'dirty mask')
    base,warm=warm_states[11]
    for event in ('epoch','close','owner'):
        for position in (1,37,128,753):
            restore(*warm);mem[FIELD:FIELD+4]=b'\xa5'*4;fault=('read',position,event);fault_seen=False
            assert not call('PO_NativeImmutableReuse_Probe',probe,'interrupted-probe') and fault_seen;fault=None
            assert mem[FIELD:FIELD+4]==b'\xa5'*4 and not bus.stores
    for corrupt_at in (5,37,293,504,506,508,510,512,541):
        restore(*warm);bus.image[base+corrupt_at]^=1
        # Critical config corruption forces cold; other corruption rejects.
        result=call('PO_NativeImmutableReuse_Probe',probe,'corrupt-snapshot')
        assert result in (0,1) and not bus.stores
    for i in range(30):
        base,warm=warm_states[i%14];restore(*warm)
        # Latch updates OR the mapper's first18 dirty bits; its remaining
        # bytes participate in snapshot integrity but are not mask bytes.
        mem[CFG+4]^=1
        assert call('PO_NativeImmutableReuse_Probe',probe,'latch-probe')==3
        mask=bytes(mem[CACHE+16:CACHE+34]);old=bytes(bus.image[base+512:base+542]);current=bytearray(old);current[i]^=1<<(i&7)
        mem[WORK+398:WORK+428]=current
        assert call('PO_NativeImmutableReuse_Latch',args(CACHE,WORK+398,WORK),'latch')
        assert bytes(mem[CACHE+16:CACHE+34])==bytes(a|b^c for a,b,c in zip(mask,old,current)) and not bus.stores
        assert call('PO_NativeImmutableReuse_Invalidate',args(CACHE),'latch-invalidate')
        n=len(bus.reads);assert not call('PO_NativeImmutableReuse_Latch',args(CACHE,WORK+398,WORK),'latch-wrong-phase') and len(bus.reads)==n
    for path in (Path(__file__),ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,compiler=build['compiler'],actual_AVR=True,profiles=14,seed=0x46911302,counts=dict(counts),result_sha256=digest.hexdigest(),maximum_stack_bytes=peak,clock_ranges={k:[min(v),max(v)] for k,v in clocks.items()},no_command_or_pixel_writes=True,canonical_image_code_pairing_verified=True,snapshot_input_comparison_and_dirty_masks_exact=True,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS IF01 protocol',sum(counts.values()),'cases',dict(counts),'stack',peak,flush=True)
if __name__=='__main__':main()
