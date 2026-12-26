#!/usr/bin/env python3
"""Exercise final AVR multi-segment DP66 Init, including transfer boundaries.

Expected state is decoded independently from the resident header. Mutated
directories and mid-transfer epoch/window/owner changes must leave the
destination, record reader, shared work, and entire SPI image unchanged.
"""
import argparse
import hashlib
import json
import random
import struct
from pathlib import Path
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('prepared','layouts','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path.resolve()),actual)==actual,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for path,h in value['source_bindings'].items():bind(Path(path),h)
        return value
    prepared=report(a.prepared/'validation.json');report(a.layouts/'validation.json')
    elf=a.prepared/'prepare.elf';program,symbols=load(elf);bind(elf)
    flash=bytearray(65536);raw=bind(a.prepared/'prepare.bin');flash[32768:32768+len(raw)]=raw
    state,records,work=0x680,0x640,0x900
    epoch,opened,front=(symbols[n]&65535 for n in ('po_epoch','po_native_prepare_open','po_native_source_front'))
    mem=bytearray(65536);bus=None;rng=random.Random(0x4697201);fault=None;fault_seen=False
    maximum_stack=0;valid=malformed=invalid=faults=0;cases=[]
    def read(at,clock):
        nonlocal fault_seen
        value=bus.read(at,clock)
        if at==0x4e and fault and len(bus.reads)==fault[0] and not fault_seen:
            fault_seen=True
            slot={'epoch':epoch,'close':opened,'owner':front}[fault[1]]
            mem[slot]=0 if fault[1]=='close' else (mem[slot]+1)&255 if fault[1]=='epoch' else mem[slot]^1
        return value
    def call(name,args):
        nonlocal maximum_stack
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};regs.update(args);saved=dict(regs);final={}
        _,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,
            flash=flash,hardware_stack=True,io_read=read,io_write=bus.write,max_steps=1000000)
        assert final[1]==0 and all(final[i]==saved[i] for i in (*range(2,18),28,29))
        assert mem[0x5d]|mem[0x5e]<<8==4351 and bus.port&16 and bus.pending is None and not bus.stores
        allowed=set(range(0x20,0x60))|set(range(state,state+42))|set(range(records,records+16))|set(range(0xc00,4352))
        assert set(writes)<=allowed,(name,set(writes)-allowed)
        stack=[at for at in writes if at>=0xc00];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        return final[24],clocks
    args={24:state&255,25:state>>8,22:work&255,23:work>>8,20:records&255,21:records>>8}
    for match in range(14):
        image=bind(a.layouts/f'fight-{match:02}.bin');layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        extra=layout['fixed_addresses']['extra'];directory=extra+437
        u16=lambda at:int.from_bytes(image[at:at+2],'little')
        u24=lambda at:int.from_bytes(image[at:at+3],'little')
        addresses=[u24(extra+n) for n in (56,59,62,65,17,20,23)]
        parts=image[directory+6];group_faults=group_bad=0
        for owner in (0,1):
            mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
            mem[epoch]=77;mem[opened]=1;mem[front]=owner;bus=CacheSPI(bytearray(image),mem)
            assert call('PO_NativeDirectRecords_Init',{24:records&255,25:records>>8,22:match})[0]
            mem[state-1:state+43]=b'\xa5'*44;mem[work-1:work+449]=rng.randbytes(450)
            context=bytes(mem)
            def attempt(candidate,params=args,record_patch=None):
                nonlocal mem,bus
                mem[:]=context
                if record_patch:
                    at,raw=record_patch;mem[records+at:records+at+len(raw)]=raw
                before_records=bytes(mem[records:records+16]);bus=CacheSPI(bytearray(candidate),mem)
                result,clocks=call('PO_NativeSourceCache_Init',params)
                assert mem[records:records+16]==before_records and mem[work-1:work+449]==context[work-1:work+449]
                assert mem[state-1]==mem[state+42]==165 and bytes(bus.image)==candidate
                if not result:assert mem[state:state+42]==b'\xa5'*42
                return result,clocks
            ok,clocks=attempt(image);assert ok
            pixels=[u24(extra+56),u24(extra+62)];tags=[u24(extra+59),u24(extra+65)]
            expected=struct.pack('<HHIII4BIIIII2B',records,work,pixels[owner^1],tags[owner^1],u24(extra+14),
                77,0,0,0,*pixels,*tags,extra+(74 if owner^1 else 28),owner,owner^1)
            assert len(expected)==42 and bytes(mem[state:state+42])==expected
            valid+=1;read_addresses=list(bus.reads)
            # Start/end and every packet directory/part transfer, including
            # prior-segment rereads used by pairwise physical-overlap checks.
            points={1,len(read_addresses),len(read_addresses)//2}
            points.update(i+1 for i,at in enumerate(read_addresses)
                if at in {directory,directory+7,*[directory+8+7*n for n in range(parts)],
                    *[directory+14+7*n for n in range(parts)]})
            for point in sorted(points):
                for mode in ('epoch','close','owner'):
                    fault=(point,mode);fault_seen=False
                    assert not attempt(image)[0] and fault_seen,(match,owner,point,mode)
                    fault=None;faults+=1;group_faults+=1
            mutations=[]
            def mutate(label,at,value,n=1):
                candidate=bytearray(image);candidate[at:at+n]=value.to_bytes(n,'little');mutations.append((label,bytes(candidate)))
            mutate('packet_magic',directory,0,4)
            for n in (0,6):mutate('segment_count',directory+6,n)
            mutate('wrong_match',directory+7,(match+1)%14)
            for n in (0,u16(directory+4)-1,u16(directory+4)+1):mutate('packet_size',directory+4,n,2)
            for part in range(parts):
                at=directory+8+part*7
                mutate('logical_begin',at,u16(at)^1,2)
                for n in (0,21 if parts>1 else 65535,u16(at+5)-1):mutate('segment_length',at+5,n,2)
                for target in (131072,65535,extra,layout['fixed_addresses']['header'],layout['fixed_addresses']['crowd_cache'],*addresses):
                    mutate('physical_region',at+2,target,3)
                if part:mutate('overlapping_segments',at+2,u24(directory+10),3)
            for label,candidate in mutations:
                assert not attempt(candidate)[0],(match,owner,label)
                malformed+=1;group_bad+=1
            for pair in ((24,0),(22,0),(20,0)):
                params=dict(args);params[pair[0]]=params[pair[0]+1]=0
                assert not attempt(image,params)[0];invalid+=1
            for off,raw in ((10,b'\0\0'),(10,b'\0\x80'),(13,b'\x0e')):
                assert not attempt(image,record_patch=(off,raw))[0];invalid+=1
        cases.append(dict(match=match,segments=parts,valid_owners=2,malformed_directories=group_bad,transfer_faults=group_faults))
        print('PASS stable pair Init',cases[-1],flush=True)
    for path in (Path(__file__),ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=prepared['compiler'],
        profiles=14,valid_owners=valid,malformed_directories=malformed,invalid_arguments=invalid,actual_transfer_faults=faults,
        expected_state_from_resident_header=True,packet_segment_boundary_faults=True,destination_atomic_on_failure=True,
        reader_work_SPI_unchanged=True,ABI_and_memory_guards=True,maximum_component_stack_bytes=maximum_stack,
        new_static_SRAM_bytes=0,new_SPI_bytes=0,cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
