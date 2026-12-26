#!/usr/bin/env python3
"""Exhaust native assembly TR47 descriptors against C, pixels and faults."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

from native_cache_spi import CacheSPI
from pack_native_packet_rows import restore
from pose_avr_test_cpu import load,run
from test_native_direct_hybrid import window

ROOT=Path(__file__).resolve().parents[1]
DIRECTORY=31669


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,required=True);p.add_argument('--candidate',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for source,digest in value['source_bindings'].items():bind(Path(source),digest)
        return value
    allocated=report(a.layouts/'validation.json');candidate=report(a.candidate/'validation.json')
    program,symbols=load(a.candidate/'prepare.elf');flash=bytearray(65536)
    raw=bind(a.candidate/'prepare.bin');flash[32768:32768+len(raw)]=raw
    table=symbols['PO_NativeDirectRecordWindows']
    assert flash[table:table+508]==bytes(v for code in range(254) for v in window(code))
    mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
    epoch_at=symbols['po_epoch']&65535;sp=0x640;output=0x700
    rng=random.Random(0x4696001);maximum_stack=0;minimum_gap=999999;calls=0;fault=None;fault_count=0
    timings={};current_references=0
    def call(name,rid=0,state=sp,to=output):
        nonlocal maximum_stack,minimum_gap,calls,fault_count,current_references
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs);final={};current_references=0
        args={24:state&255,25:state>>8,20:rid&255,21:rid>>8&255,22:rid>>16&255,23:rid>>24,18:to&255,19:to>>8}
        if name=='PO_NativeDirectRecords_Init':args={24:sp&255,25:sp>>8,22:rid}
        regs.update(args)
        def read(at,clock):
            nonlocal fault_count
            value=bus.read(at,clock)
            if at==0x4e and fault and (not fault_count or fault[1]):
                fault_count+=1;mem[epoch_at]=(mem[epoch_at]+1)&255
                if fault[0]=='corrupt':value^=128
            return value
        def instruction(pc,*unused):
            nonlocal current_references
            if pc==symbols['PO_NativeDirectRecords_DescribeReference']:current_references+=1
        value,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,
            flash=flash,hardware_stack=True,io_read=read,io_write=bus.write,instruction_hook=instruction,max_steps=2000000)
        assert final[1]==0 and all(final[i]==v for i,v in saved.items() if i not in args)
        assert mem[0x5d]|mem[0x5e]<<8==4351 and bus.port&16 and bus.pending is None
        assert all(0x20<=at<0x60 or sp<=at<sp+16 or output<=at<output+6 or 0x1000<=at<=4351 for at in writes),(name,writes)
        stack=[at for at in writes if at>=0x1000];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        minimum_gap=min(minimum_gap,bus.minimum_read_gap);calls+=1
        return value,clocks
    fixtures=[]
    for case in allocated['cases']:
        match=case['match'];image=bind(a.layouts/f'fight-{match:02}.bin',case['sha256'])
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));packet=bytearray(layout['packed_records']['bytes'])
        for part in layout['packed_records']['segments']:packet[part['logical']:part['logical']+part['bytes']]=image[part['address']:part['address']+part['bytes']]
        fixtures.append((match,image,layout,[restore(packet,i) for i in range(layout['packed_records']['records'])]))
    def initialize(image,match):
        nonlocal bus
        mem[epoch_at]=77;mem[sp-1:sp+17]=b'\xa5'*18;bus=CacheSPI(bytearray(image),mem)
        assert call('PO_NativeDirectRecords_Init',match)[0]
        assert mem[sp-1]==mem[sp+16]==165
        return bytes(mem[sp:sp+16])
    def pair(image,state,rid,expected=None,success=True,fallback=False,to=output,ptr=sp,epoch=77):
        nonlocal bus,fault_count
        results=[];references=[];clocks=[]
        for name in ('PO_NativeDirectRecords_Describe','PO_NativeDirectRecords_DescribeReference'):
            mem[sp:sp+16]=state;mem[epoch_at]=epoch;mem[output-1:output+7]=b'\xa5'*8;fault_count=0
            bus=CacheSPI(bytearray(image),mem)
            result,cycles=call(name,rid,ptr,to);references.append(current_references);clocks.append(cycles)
            assert not bus.stores
            results.append((result,bytes(mem[sp:sp+16]),bytes(mem[output:output+6]),mem[epoch_at],fault_count))
            assert mem[output-1]==mem[output+6]==mem[sp-1]==mem[sp+16]==165
        assert results[0]==results[1],('descriptor differs',rid,results)
        assert bool(results[0][0])==success,(rid,results[0])
        assert references[0]==int(fallback) and references[1]==1,(rid,references)
        if success and to:
            address,prefix,length=struct.unpack('<IBB',results[0][2])
            assert prefix+length<=22
            reconstructed=bytes(prefix)+image[address:address+length]+bytes(22-prefix-length)
            if expected is not None:assert reconstructed==expected,(rid,address,prefix,length)
            if not length:assert address==0 and prefix==22
        elif to:assert results[0][2]==b'\xa5'*6
        return clocks,results[0]
    real_records=0
    for match,image,layout,records in fixtures:
        state=initialize(image,match);sums=[0,0];extrema=[[10**9,0],[10**9,0]]
        for rid,expected in enumerate(records):
            measured,_=pair(image,state,rid,expected)
            for i,c in enumerate(measured):sums[i]+=c;extrema[i]=[min(extrema[i][0],c),max(extrema[i][1],c)]
            real_records+=1
        timings[match]=dict(records=len(records),assembly_clocks=sums[0],C_clocks=sums[1],assembly_range=extrema[0],C_range=extrema[1])
        print('PASS assembly/C descriptors',match,len(records),sums,flush=True)
    # Every code, both banks, legal packet ends. Each index uses a separately
    # generated literal; the independent22-byte row oracle checks reconstruction.
    rows=254;pool=12+3*rows;packet=bytearray(pool);struct.pack_into('<4sHHHH',packet,0,b'TR47',rows,12,pool,0)
    expected=[]
    for code in range(254):
        prefix,length=window(code);offset=len(packet)-pool if length else 0
        struct.pack_into('<HB',packet,12+code*3,offset,code);literal=rng.randbytes(length);packet+=literal
        expected.append(bytes(prefix)+literal+bytes(22-prefix-length))
    struct.pack_into('<H',packet,10,len(packet));match,valid,layout,records=fixtures[11]
    def placed(parts):
        image=bytearray(valid);directory=b'PT52'+struct.pack('<HBB',len(packet),len(parts),11)
        for logical,at,n in parts:
            image[at:at+n]=packet[logical:logical+n];directory+=struct.pack('<H',logical)+at.to_bytes(3,'little')+struct.pack('<H',n)
        image[DIRECTORY:DIRECTORY+43]=directory.ljust(43,b'\0');return bytes(image)
    synthetic=0;all_codes=set();single=[]
    for base in (4096,65536-len(packet),69632,131072-len(packet)):
        image=placed([(0,base,len(packet))]);state=initialize(image,11);single.append((image,state,base))
        for code in range(254):pair(image,state,code,expected[code]);synthetic+=1;all_codes.add(code)
    # Overlapping-segment boundary coverage remains supported by the generic
    # fallback, including metadata split across the first22-byte part.
    image=placed([(0,4096,22),(1,65536,len(packet)-1)]);state=initialize(image,11);fallback_cases=0
    for code in range(254):pair(image,state,code,expected[code],fallback=True);fallback_cases+=1
    malformed=0
    image,state,base=single[0]
    for rid,patch in ((0,b'\0\0\xfe'),(0,b'\0\0\xff'),(253,b'\1\0\xfd'),
        (0,b'\xff\xff\0'),(0,struct.pack('<HB',len(packet)-pool,0)),
        (0,struct.pack('<HB',len(packet)-pool-21,21))):
        corrupt=bytearray(image);at=base+12+rid*3;corrupt[at:at+3]=patch
        pair(bytes(corrupt),state,rid,success=False);malformed+=1
    for rid in (rows,65535,65536,131072,0xffffffff):pair(image,state,rid,success=False);malformed+=1
    for ptr,to in ((0,output),(sp,0),(0,0)):pair(image,state,0,success=False,ptr=ptr,to=to);malformed+=1
    for error in (1,2,3,255):
        changed=bytearray(state);changed[15]=error
        pair(image,changed,0,expected[0],success=error==3);malformed+=1
    changed=bytearray(state);changed[10:12]=b'\0\0';pair(image,changed,0,success=False);malformed+=1
    # Retry behavior must match the C reader exactly. One-shot corruption is
    # discarded; permanent interruption retries9times then remains atomic.
    fault_cases=0
    for mode in ('epoch','corrupt'):
        for permanent in (False,True):
            fault=(mode,permanent)
            _,result=pair(image,state,21,expected[21],success=not permanent)
            assert result[-1]==(27 if permanent else 1),result
            if permanent:assert result[1][15]==3
            fault_cases+=1
    fault=None
    # Guarded cached-state shapes delegate to C rather than invent a source.
    for at,raw in ((4,b'\1\0'),(6,b'\0\0'),(12,b'\0'),(0,(131072).to_bytes(4,'little'))):
        changed=bytearray(state);changed[at:at+len(raw)]=raw
        # Generic malformed states can either reject or refresh a directory;
        # compare the implementations without pre-assuming the result.
        mem[sp:sp+16]=changed;mem[epoch_at]=77;bus=CacheSPI(bytearray(image),mem);mem[output:output+6]=b'\xa5'*6
        ok,_=call('PO_NativeDirectRecords_DescribeReference',0)
        pair(image,changed,0,None,success=bool(ok),fallback=True);fallback_cases+=1
    for path in (Path(__file__),ROOT/'src/NativeDirectRecordDescribe.s',ROOT/'src/NativeDirectRecordDescribeABI.c',
        ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/test_native_direct_hybrid.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=candidate['compiler'],
        real_record_differentials=real_records,profiles=14,synthetic_window_cases=synthetic,window_codes=len(all_codes),
        fallback_differentials=fallback_cases,malformed_and_API_cases=malformed,epoch_corruption_fault_cases=fault_cases,
        native_completed_SPI_reads=True,SPI_writes=0,minimum_SPI_read_gap=minimum_gap,maximum_component_stack_bytes=maximum_stack,
        AVR_calls=calls,per_profile_timings=timings,whole_game_preparation_deadline_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS assembly record descriptor',real_records,'real;',synthetic,'windows;',fallback_cases,'fallback;',fault_cases,'faults',flush=True)


if __name__=='__main__':main()
