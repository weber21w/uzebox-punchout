#!/usr/bin/env python3
"""Exercise the linked immutable publisher with incoming IRQ I=0 and I=1."""
import argparse,hashlib,json,random,struct
from pathlib import Path
from collections import Counter
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]
CATALOG,COMMANDS=0x200,0x280

def main():
    p=argparse.ArgumentParser();p.add_argument('--prepared',type=Path,required=True);p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    build=json.loads(bind(a.prepared/'validation.json'));assert build['passed']
    for path,h in build['source_bindings'].items():bind(path,h)
    elf=a.prepared/'renderer.elf';program,symbols=load(elf);bind(elf);flash=bind(a.prepared/'renderer.bin').ljust(65536,b'\0');counts=Counter();digest=hashlib.sha256();rng=random.Random(0x46911102);atomic_writes=0
    ds,de,bss=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'))
    def compare(m,buffer,wide,irq,change=None,opened=1,epoch=91,owner=None,null=False):
        nonlocal atomic_writes
        raw=images[m];layout=layouts[m];v=layout['immutable_sources'];meta=layout['native_row_lookup']['segments'][0]['address'];front=int.from_bytes(raw[31249:31251],'little');back=int.from_bytes(raw[31252:31254],'little');blank=int.from_bytes(raw[meta+16:meta+18],'little')
        src=struct.pack('<HHIHHIIHBBBB',v['rows'],v['zero_ID'],v['zero_address'],front,back,int.from_bytes(raw[31255:31258],'little'),meta,layout['native_row_lookup']['stream_bytes'],m,len(v['segments']),91,1)
        for s in v['segments']:src+=struct.pack('<HHI',s['first_ID'],s['rows'],s['address'])
        src+=bytes(50-len(src));state=bytearray(struct.pack('<7H3s6sBB16s9B',CATALOG,0xb00,front,back,back if buffer else front,v['zero_ID'],blank,b'ABC',b'ABCDEF',buffer^1,buffer,bytes(16),91,0,2,144,0,90,21,64 if wide else 48,wide))
        if change:
            area,offset,value=change
            if area=='command':state[offset:offset+len(value)]=value
            else:src=src[:offset]+value+src[offset+len(value):]
        mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x5f]=irq*128;mem[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
        mem[CATALOG-1:CATALOG+51]=b'\xa5'*52;mem[CATALOG:CATALOG+50]=src;mem[COMMANDS-1:COMMANDS+51]=b'\xa5'*52;mem[COMMANDS:COMMANDS+50]=state
        def put(n,v,z=1):at=symbols[n]&65535;mem[at:at+z]=v.to_bytes(z,'little')
        def get(n,z=1):at=symbols[n]&65535;return int.from_bytes(mem[at:at+z],'little')
        put('po_epoch',epoch);put('po_native_prepare_open',opened);put('po_native_source_front',buffer^1 if owner is None else owner);put('po_command_front',0x1234,2);put('po_native_initial_trim',57);put('po_native_erase_gap',101)
        names=(('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1),('po_native_source_front',1),('po_native_prepare_open',1));before=tuple(get(n,z) for n,z in names);last=before
        def instruction(pc,t,r,mm):
            nonlocal last,atomic_writes
            now=tuple(get(n,z) for n,z in names)
            if now!=last:assert not mm[0x5f]&128,('atomic store with IRQ enabled',pc);atomic_writes+=1;last=now
        registers={r:rng.randrange(256) for r in (*range(2,18),28,29)};registers.update({24:0 if null else COMMANDS&255,25:0 if null else COMMANDS>>8});final={}
        _,clock,_,writes,reads=run(program,symbols['PO_NativeImmutableCommands_Publish'],mem,0,0,0,0,registers=registers,registers_out=final,flash=flash,hardware_stack=True,max_steps=10000,instruction_hook=instruction)
        assert final[1]==0 and all(final[r]==registers[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little')
        assert bool(mem[0x5f]&128)==bool(irq) and bytes(mem[CATALOG:CATALOG+50])==src
        assert mem[CATALOG-1]==mem[CATALOG+50]==mem[COMMANDS-1]==mem[COMMANDS+50]==165
        allowed=set(range(0x20,0x60))|set(range(ds,bss))|set(range(COMMANDS,COMMANDS+50))|set(range(0xf00,4352));assert set(writes)<=allowed and set(reads)<=(allowed|set(range(CATALOG,CATALOG+50)))
        after=tuple(get(n,z) for n,z in names);ok=final[24]
        if ok:assert after==(back if buffer else front,21,112 if wide else 0,buffer,0) and mem[COMMANDS+43]==3
        else:assert after==before and bytes(mem[COMMANDS:COMMANDS+50])==state
        if change is None and owner is None and opened and epoch==91 and not null:assert ok
        else:assert not ok,(m,buffer,wide,irq,change,opened,epoch,owner,null)
        counts['accepted' if ok else 'rejected']+=1;counts['incoming_I'+str(irq)]+=1;digest.update(repr((m,buffer,wide,irq,change,opened,epoch,owner,null,ok,after,bytes(mem[COMMANDS:COMMANDS+50]),bool(mem[0x5f]&128))).encode())
    images={};layouts={}
    for m in range(14):images[m]=bind(a.layouts/f'fight-{m:02}.bin');layouts[m]=json.loads(bind(a.layouts/f'fight-{m:02}.json'))
    for m in range(14):
        for buffer in (0,1):
            for wide in (0,1):
                for irq in (0,1):compare(m,buffer,wide,irq)
    for irq in (0,1):
        for offset,values in ((42,(1,2,3,255)),(43,(0,1,3,255)),(23,(0,2,255)),(24,(1,2,255)),(41,(0,90,92,255))):
            for value in values:compare(11,0,0,irq,change=('command',offset,bytes((value,))))
        for offset in (0,4,6,8):compare(11,0,0,irq,change=('command',offset,b'\0\0'))
        for value in (0,2,255):compare(11,0,0,irq,change=('source',25,bytes((value,))))
        for owner in (0,2,255):compare(11,0,0,irq,owner=owner)
        compare(11,0,0,irq,opened=0);compare(11,0,0,irq,epoch=92);compare(11,0,0,irq,null=True)
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,compiler=build['compiler'],counts=dict(counts),all14_catalogs=True,incoming_IRQ_I_both_values=True,IRQ_I_bit_restored=True,all_front_metadata_stores_observed_with_I_clear=True,observed_atomic_write_changes=atomic_writes,public_state_and_ABI_verified=True,physical_preempting_ISR_executed=False,full_field469_and_bout_verified=False,result_sha256=digest.hexdigest(),source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS immutable IRQ publication',dict(counts),digest.hexdigest(),flush=True)
if __name__=='__main__':main()
