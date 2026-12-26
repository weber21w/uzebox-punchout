#!/usr/bin/env python3
"""Adversarial exact C/ASM immutable Push tests using the linked field build."""
import argparse,hashlib,json,random,struct
from collections import Counter
from pathlib import Path
from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI
ROOT=Path(__file__).resolve().parents[1]
SOURCES,COMMANDS,ROW,BATCH=0x200,0x240,0x400,0xb00

def main():
    p=argparse.ArgumentParser();p.add_argument('--prepared',type=Path,required=True);p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    prior=json.loads(bind(a.prepared/'validation.json'));assert prior['passed'] and prior['counts']['fields']==128
    for path,h in prior['source_bindings'].items():bind(path,h)
    targets=[]
    for kind in ('C','ASM'):
        elf=a.prepared/kind/'commands.elf';program,symbols=load(elf);bind(elf);flash=bind(a.prepared/kind/'commands.bin').ljust(65536,b'\0');targets.append((kind,program,symbols,flash))
    images={};sources={};blanks={};commands={}
    for m in range(14):
        image=bind(a.layouts/f'fight-{m:02}.bin');layout=json.loads(bind(a.layouts/f'fight-{m:02}.json'));v=layout['immutable_sources'];meta=layout['native_row_lookup']['segments'][0]['address'];blanks[m]=int.from_bytes(image[meta+16:meta+18],'little');images[m]=image
        front=int.from_bytes(image[31249:31251],'little');back=int.from_bytes(image[31252:31254],'little');pose=int.from_bytes(image[31255:31258],'little')
        s=struct.pack('<HHIHHIIHBBBB',v['rows'],v['zero_ID'],v['zero_address'],front,back,pose,meta,layout['native_row_lookup']['stream_bytes'],m,len(v['segments']),91,1)
        for span in v['segments']:s+=struct.pack('<HHI',span['first_ID'],span['rows'],span['address'])
        sources[m]=s+bytes(50-len(s))
        commands[m]=struct.pack('<7H3s6sBB16s9B',SOURCES,BATCH,front,back,front,v['zero_ID'],blanks[m],b'ABC',b'ABCDEF',1,0,bytes(16),91,0,1,1,0,90,21,48,0)
        assert len(commands[m])==50
    rng=random.Random(0x469110c1);counts=Counter();digest=hashlib.sha256();stack=Counter();clocks=[]
    def compare(label,m=11,row=None,changes=(),source_changes=(),opened=1,owner=1,epoch=91,null=0,expected=None):
        r=struct.pack('<IHHBBB',0,blanks[m],blanks[m],88,88,88) if row is None else row;state=bytearray(commands[m]);source=bytearray(sources[m]);results=[]
        for at,v in changes:state[at:at+len(v)]=v
        for at,v in source_changes:source[at:at+len(v)]=v
        for kind,program,symbols,flash in targets:
            mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
            ds,de,bss=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'));mem[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
            def put(n,v):mem[symbols[n]&65535]=v
            put('po_epoch',epoch);put('po_native_prepare_open',opened);put('po_native_source_front',owner)
            mem[SOURCES-1:SOURCES+51]=b'\xa5'*52;mem[SOURCES:SOURCES+50]=source
            mem[COMMANDS-1:COMMANDS+51]=b'\xa5'*52;mem[COMMANDS:COMMANDS+50]=state
            mem[ROW-1:ROW+12]=b'\xa5'*13;mem[ROW:ROW+11]=r
            mem[BATCH-1:BATCH+251]=b'\xa5'*252
            bus=CacheSPI(bytearray(images[m]),mem);saved={reg:rng.randrange(256) for reg in (*range(2,18),28,29)};saved.update({24:COMMANDS&255,25:COMMANDS>>8,22:ROW&255,23:ROW>>8})
            if null:saved[24 if null==1 else 22]=saved[25 if null==1 else 23]=0
            final={};_,cost,_,writes,reads=run(program,symbols['PO_NativeImmutableCommands_Push'],mem,0,0,0,0,registers=saved,registers_out=final,flash=flash,hardware_stack=True,max_steps=200000,io_read=bus.read,io_write=bus.write)
            assert final[1]==0 and all(final[reg]==saved[reg] for reg in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little'),(label,kind,'ABI')
            assert bytes(mem[SOURCES:SOURCES+50])==source and bytes(mem[ROW:ROW+11])==r
            writable=set(range(0x20,0x60))|set(range(ds,bss))|set(range(COMMANDS,COMMANDS+50))|set(range(BATCH,BATCH+250))|set(range(0xd00,4352))
            readable=writable|set(range(SOURCES,SOURCES+50))|set(range(ROW,ROW+11))
            assert set(writes)<=writable and set(reads)<=readable,(label,kind,'bounds',sorted(set(writes)-writable),sorted(set(reads)-readable))
            for at,n in ((SOURCES,50),(COMMANDS,50),(ROW,11),(BATCH,250)):assert mem[at-1]==mem[at+n]==165
            assert not bus.reads and bus.port&16 and bus.pending is None and bus.pending_store is None
            command=65536+int.from_bytes(state[8:10],'little');assert all(command<=at<command+1520 for at,value in bus.stores)
            used=[x for x in writes if x>=0xd00];stack[kind]=max(stack[kind],4352-min(used) if used else 0)
            results.append((final[24],bytes(mem[COMMANDS:COMMANDS+50]),bytes(mem[BATCH:BATCH+250]),tuple(bus.stores)))
            if label=='valid-flush':clocks.append((kind,cost))
        assert results[0]==results[1],(label,m,r.hex(),changes,source_changes,opened,owner,epoch,null,[(x[0],x[1].hex(),len(x[3])) for x in results])
        if expected is not None:assert results[0][0]==expected,(label,m,'expected',expected,results[0][0])
        counts[label]+=1;digest.update(repr((label,m,r.hex(),changes,source_changes,opened,owner,epoch,null,results[0])).encode())
    for m in range(14):
        for y in (0,1,9,90,143):
            compare('valid-flush' if y==9 else 'valid',m,changes=((44,bytes((y,))),(45,bytes((80 if y==9 else 0,)))),expected=1)
    for x in range(256):compare('all-X',row=struct.pack('<IHHBBB',0,blanks[11],blanks[11],x,88,88),expected=int(16<=x<=143))
    for id in (0,1,1134,1135,32767,32768,65535,65536,0x7fffffff,0xffffffff):compare('ID-boundaries',row=struct.pack('<IHHBBB',id,blanks[11],blanks[11],88,88,88))
    for which in (0,1):
        for pc in (0,1,16383,16384,32767,32768,65535):
            actors=[blanks[11],blanks[11]];actors[which]=pc;compare('PC-boundaries',row=struct.pack('<IHHBBB',0,*actors,88,88,88),expected=int(0<pc<(16384 if which==0 else 32768)))
    for offset in (42,43):
        for value in range(256):compare('phase-status',changes=((offset,bytes((value,))),))
    for offset in (23,24,44):
        for value in range(256):compare('owner-buffer-rows',changes=((offset,bytes((value,))),))
    for owner in (0,1,2,255):
        for opened in (0,1):
            for epoch in (0,90,91,92,255):compare('admission',owner=owner,opened=opened,epoch=epoch,expected=int(owner==1 and opened and epoch==91))
    for null in (1,2):compare('NULL',null=null,expected=0)
    for offset in (0,2):compare('NULL-owned-pointer',changes=((offset,b'\0\0'),),expected=0)
    for ready in (0,2,255):compare('source-not-ready',source_changes=((25,bytes((ready,))),),expected=0)
    for n in range(2048):
        m=rng.randrange(14);row=struct.pack('<IHHBBB',rng.choice((0,int.from_bytes(sources[m][:2],'little')-1,rng.randrange(65536),rng.getrandbits(32))),rng.randrange(65536),rng.randrange(65536),rng.randrange(256),rng.randrange(256),rng.randrange(256))
        compare('seeded-row-fuzz',m,row=row)
    for n in range(256):
        m=rng.randrange(14);row=struct.pack('<IHHBBB',rng.randrange(int.from_bytes(sources[m][:2],'little')),rng.randrange(1,16384),rng.randrange(1,32768),rng.randrange(16,144),rng.randrange(256),rng.randrange(256))
        compare('seeded-valid-row-fuzz',m,row=row,expected=1)
    for path in (Path(__file__),ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,compiler=prior['compiler'],profiles=14,actual_AVR_and_kernel_SPI=True,exact_C_ASM=True,counts=dict(counts),cases=sum(counts.values()),result_sha256=digest.hexdigest(),maximum_stack_bytes=dict(stack),single_Push_flush_clocks=clocks,field469_verified=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS immutable Push',dict(counts),dict(stack),digest.hexdigest(),flush=True)
if __name__=='__main__':main()
