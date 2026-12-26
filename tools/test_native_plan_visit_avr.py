#!/usr/bin/env python3
"""Differentially execute the ASM callback and retained v90 C callback."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

from generate_native_batched_plan import choices
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]
PLAN,COMMANDS,FG,CACHE,RECORDS,ROW,BATCH=0x640,0x680,0x6c0,0x6d0,0x700,0x740,0x800
SPANS=((PLAN,13),(COMMANDS,50),(FG,6),(CACHE,20),(RECORDS,16),(ROW,11),(BATCH,250))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared',type=Path,required=True)
    parser.add_argument('--reference',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True);bindings={}
    (args.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert expected is None or expected==digest,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw
    targets=[]
    for folder,entry in ((args.prepared,'PO_NativeFightPlan_VisitAsm'),(args.reference,'visit')):
        built=json.loads(bind(folder/'validation.json'));assert built['passed']
        for path,digest in built['source_bindings'].items():bind(path,digest)
        targets.append((load(folder/'rows.elf'),bind(folder/'rows.bin').ljust(65536,b'\0'),entry))
        bind(folder/'rows.elf')
    rng=random.Random(0x4699101);seed_image=bytes(rng.randrange(256) for _ in range(131072))
    digest=hashlib.sha256();count=failures=0;stacks=[0,0];clocks=[0,0];kinds={}

    def execute(target,ram,image,y,phase,fault,registers):
        (program,symbols),flash,entry=target;mem=bytearray(ram)
        start,end,bss=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'))
        mem[start:end]=flash[symbols['__data_load_start']:symbols['__data_load_start']+end-start]
        mem[end:bss]=bytes(bss-end)
        for name,value in (('po_epoch',77),('po_native_prepare_open',1),('po_error',0)):
            mem[symbols[name]&65535]=value
        mem[0x22]=0xb5;mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
        bus=CacheSPI(bytearray(image),mem);seen=False;transfers=0
        def write(at,value,cycle):
            nonlocal seen,transfers
            if at==0x4e:
                transfers+=1
                if fault and transfers==fault[1]:
                    seen=True
                    key='po_epoch' if fault[0]=='epoch' else 'po_native_prepare_open'
                    mem[symbols[key]&65535]=78 if fault[0]=='epoch' else 0
            bus.write(at,value,cycle)
        final={};saved=dict(registers)
        saved.update({24:PLAN&255,25:PLAN>>8,22:y,20:phase,18:ROW&255,19:ROW>>8})
        _,cycles,_,writes,reads=run(program,symbols[entry],mem,0,0,0,0,
            registers=saved,registers_out=final,flash=flash,hardware_stack=True,
            io_read=bus.read,io_write=write,max_steps=1000000)
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)),entry
        assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little')
        assert bus.port&16 and bus.pending is None and bus.pending_store is None
        allowed=set(range(0x20,0x60))|set(range(start,bss))|set(range(0xf00,4352))
        for at,n in SPANS:allowed.update(range(at,at+n))
        assert set(writes)<=allowed,(entry,set(writes)-allowed)
        assert set(reads)<=allowed,(entry,set(reads)-allowed)
        for at,n in SPANS:assert mem[at-1]==mem[at+n]==165,(entry,hex(at),n)
        # Only private state, semantic output, batch and explicit SPI payload
        # may differ from input; immutable descriptors and capacities survive.
        for at,n in ((COMMANDS,50),(FG,6),(CACHE,20),(RECORDS,16)):
            assert mem[at:at+n]==ram[at:at+n]
        stack=[at for at in writes if at>=0xf00]
        footprint=4352-min(stack) if stack else 0
        result=(final[24],bytes(mem[PLAN:PLAN+13]),bytes(mem[ROW:ROW+11]),
            bytes(mem[BATCH:BATCH+250]),bytes(bus.image),bus.reads,bus.stores,seen,transfers)
        return result,cycles,footprint

    def case(capacity,row_index,phase,kind='capacity-row',changes=None,fault=None):
        nonlocal count,failures
        limit=choices(capacity);out=limit>>3
        values=dict(epoch=77,error=0,state_phase=3,rows=row_index,used=row_index%out*9,
                    limit=limit,y=(80+row_index)&255,id=17,a=0x1234,b=0x4567,x=88,
                    fg_address=0x2400,command=0x3000,record_rows=1135)
        values.update(changes or {})
        ram=bytearray([165])*65536
        ram[PLAN:PLAN+13]=struct.pack('<HHH7B',COMMANDS,FG,values['command'],values['epoch'],
            values['error'],values['state_phase'],values['rows'],values['used'],values['limit'],0)
        ram[COMMANDS:COMMANDS+50]=bytes(50)
        struct.pack_into('<HH',ram,COMMANDS,CACHE,BATCH);ram[COMMANDS+46]=capacity
        ram[FG:FG+6]=struct.pack('<IBB',values['fg_address'],77,1)
        ram[CACHE:CACHE+20]=bytes(20);struct.pack_into('<H',ram,CACHE,RECORDS)
        ram[RECORDS:RECORDS+16]=bytes(16);struct.pack_into('<H',ram,RECORDS+10,values['record_rows'])
        ram[ROW:ROW+11]=struct.pack('<IHHBBB',values['id'],values['a'],values['b'],values['x'],73,211)
        ram[BATCH:BATCH+250]=bytes((i*37+row_index)&255 for i in range(250))
        registers={r:rng.randrange(256) for r in (*range(2,18),28,29)}
        outputs=[]
        for i,target in enumerate(targets):
            result,cycles,footprint=execute(target,ram,seed_image,values['y'],phase,fault,registers)
            outputs.append(result);stacks[i]=max(stacks[i],footprint);clocks[i]+=cycles
        assert outputs[0]==outputs[1],(count,kind,capacity,row_index,phase,values,fault,
            [(r[0],r[1].hex(),r[2].hex(),r[7:]) for r in outputs])
        result=outputs[0];count+=1;failures+=not result[0];kinds[kind]=kinds.get(kind,0)+1
        digest.update(struct.pack('<HBBBB',capacity,row_index,phase,result[0],result[7])+result[1]+result[2]+result[3])
        digest.update(hashlib.sha256(result[4]).digest())

    for capacity in range(10,251,10):
        for row_index in range(144):
            for phase in (0,1):case(capacity,row_index,phase)
    boundaries=(('id',(0,1134,1135,65535,65536,0xffffffff)),('a',(0,1,16383,16384,65535)),
        ('b',(0,1,32767,32768,65535)),('x',(0,15,16,143,144,255)),
        ('record_rows',(0,17,18,65535)),('state_phase',(0,1,2,3,4,255)),
        ('error',(0,1,255)),('epoch',(0,76,77,78,255)),('y',(0,79,80,81,223,224,255)))
    for key,items in boundaries:
        for value in items:
            for phase in (0,1,255):case(90,0,phase,'boundary',{key:value})
    for capacity in range(10,251,10):
        for phase in (0,1):
            row_index=0 if not phase else (choices(capacity)>>3)-1
            for mode in ('epoch','close'):
                for ordinal in (1,4,5):case(capacity,row_index,phase,'SPI-fault',fault=(mode,ordinal))
        for address in (65535,131071,131072,0xffffffff):
            case(capacity,0,0,'read-range',{'fg_address':address})
        case(capacity,(choices(capacity)>>3)-1,1,'write-range',{'command':65535})
    for _ in range(4096):
        capacity=rng.choice(tuple(range(10,251,10)));row_index=rng.randrange(144)
        key,items=rng.choice(boundaries);changes={key:rng.choice(items)}
        if rng.randrange(4)==0:changes['used']=rng.randrange(capacity-8)
        if rng.randrange(4)==0:changes['rows']=rng.randrange(256)
        case(capacity,row_index,rng.choice((0,1,2,255)),'seeded-fuzz',changes)
    for path in (Path(__file__),ROOT/'tools/generate_native_batched_plan.py',ROOT/'tools/native_cache_spi.py',
                 ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/test_native_packet_raster.py'):bind(path)
    for path,sha in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==sha,path
    result=dict(passed=True,component_only=True,ship_eligible=False,cases=count,rejections=failures,
        cases_by_kind=kinds,seed=0x4699101,result_sha256=digest.hexdigest(),
        original_v90_C_callback_executed=True,all_25_capacities_all_144_rows_both_phases=True,
        complete_private_RAM_and_SPI_differential=True,ABI_and_canaries=True,
        maximum_stack_bytes=stacks,total_callback_clocks=clocks,source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS plan callback differential',count,'rejections',failures,'stack',stacks,flush=True)


if __name__=='__main__':main()
