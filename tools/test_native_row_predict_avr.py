#!/usr/bin/env python3
"""Execute the bounded predictor on host C and real AVR instructions.

SPI/block-reader costs are deliberately excluded: this verifies the row
operand decoder, its exact bounds, ABI, output guards and physical stack.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import host_compiler, tool
from native_row_predict import encode, decode
from native_row_predict_packed import PredictRows
from pose_avr_test_cpu import load, run

ROOT=Path(__file__).resolve().parents[1]


def result_bytes(row):
    spi=row['spi'];draws=row['draws']
    flags=(1 if spi else 0)|(2 if draws else 0)|(4 if len(draws)>1 else 0)|(8 if row['ko'] else 0)|(16 if spi and spi[3] else 0)
    return struct.pack('<IIHH4B',spi[0] if spi else 0,spi[1] if spi else 0,
        draws[0][0] if draws else 0,draws[1][0] if len(draws)>1 else 0,
        draws[0][1] if draws else 0,draws[1][1] if len(draws)>1 else 0,spi[2] if spi else 0,flags)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--packed',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false}\n');bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    manifest=json.loads(bind(args.packed/'validation.json'));assert manifest['passed'] and manifest['format']=='NR44'
    for path,digest in manifest['source_bindings'].items():
        assert hashlib.sha256(bind(Path(path))).hexdigest()==digest
    queries=[];avr_queries=[];payloads=set();allocated_rows=0
    for case in manifest['cases']:
        raw=bind(args.packed/f"logical-{case['match']:02}.bin")
        assert hashlib.sha256(raw).hexdigest()==case['logical_sha256']
        physical=bind(args.packed/f"lookup-{case['match']:02}.bin")
        assert hashlib.sha256(physical).hexdigest()==case['sha256']
        reader=PredictRows(physical)
        classes=struct.unpack_from('<H',physical,6)[0];word=lambda at:struct.unpack_from('<H',raw,at)[0]
        vs=set();es=set()
        for root in range(classes+1):
            p=word(root*2)
            if p&32768:vs.add(p&32767);continue
            if not p:continue
            n=raw[p];p+=1
            for _ in range(n):
                other=raw[p];p+=1
                if other==255:p+=2
                flags=raw[p];p+=1+bool(flags&1)+bool(flags&2)+bool(flags&4)
                vs.add(word(p));p+=2
                if flags&8:es.add(word(p));p+=2
        selected=[]
        for p in vs-{0,32767}:
            mask,empty,at,size=reader.vector_info(p)
            count=mask.bit_count()
            if not reader.layout_version:
                size,stored=raw[at:at+2];assert stored==count;at+=2
            selected.append((raw[at:at+size],count))
        for p in es:
            n=raw[p];p+=1
            for _ in range(n):
                mask,length=raw[p+2:p+4];p+=4;count=mask.bit_count()
                if reader.layout_version:selected.append((raw[p:p+length],count))
                else:
                    size,stored=raw[p:p+2];assert size+2==length and stored==count
                    selected.append((raw[p+2:p+2+size],count))
                p+=length
        for raw,count in sorted(set(selected)):
            decoded=decode(raw,count);allocated_rows+=count
            if (raw,count) not in payloads:
                payloads.add((raw,count))
                for index,row in enumerate(decoded):
                    query=(raw,count,index,result_bytes(row));queries.append(query)
                    if case['match'] in (0,11):avr_queries.append(query)
    rng=random.Random(0x4694400)
    for index in range(2048):
        rows=[]
        for _ in range(rng.randrange(1,9)):
            kind=rng.randrange(7);n=(1,0,0,1,2,2,rng.randrange(1,3))[kind]
            has_spi=kind in (1,3,4,6)
            normal=rng.choice((0,131071,rng.randrange(131072)))
            spi=(normal,normal if rng.randrange(3) else rng.randrange(131072),rng.randrange(256),bool(rng.randrange(2))) if has_spi else None
            draws=[(rng.choice((1,(1<<(14+slot))-1,rng.randrange(1,1<<(14+slot)))),rng.randrange(256)) for slot in range(n)]
            rows.append(dict(ko=kind==6,draws=draws,spi=spi))
        raw=encode(rows);assert decode(raw,len(rows))==rows
        selected=rng.randrange(len(rows));query=(raw,len(rows),selected,result_bytes(rows[selected]));queries.append(query)
        if index<256:avr_queries.append(query)
    # Deterministic malformed payloads are classified by the independent
    # decoder; accepted random streams must also produce exactly equal fields.
    for index in range(4096):
        count=rng.randrange(1,9);raw=rng.randbytes(rng.randrange(1,81));selected=rng.randrange(count)
        try:expected=result_bytes(decode(raw,count)[selected])
        except ValueError:expected=None
        query=(raw,count,selected,expected);queries.append(query)
        if index<256:avr_queries.append(query)
    for raw,count,selected,expected in list(avr_queries[:64]):
        for cut in (0,len(raw)-1):
            truncated=raw[:cut]
            queries.append((truncated,count,selected,None));avr_queries.append((truncated,count,selected,None))
    queries.extend((b'\0',count,selected,None) for count,selected in ((0,0),(9,0),(1,1),(8,8),(255,0)))
    avr_queries.extend(queries[-5:])
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;typedef uint32_t u32;\n')
    wrapper=out/'wrapper.c';wrapper.write_text('''#include "PunchOutNativeRowPredict.h"
#ifdef __AVR__
u8 PO_NativeRowPredict_Read(u16 a){return *(const u8 *)(a-0x3000+0x800);}
#else
u8 source_data[65536];unsigned read_count,read_low,read_high;
u8 PO_NativeRowPredict_Read(u16 a){++read_count;if(a<read_low)read_low=a;if(a>read_high)read_high=a;return source_data[a];}
#endif
u8 test_state_size(void){return sizeof(PO_NativeRowPredictState);}
u8 test_stream(u16 at,u8 bytes,u8 count,PO_NativeRowProgram *to){
 PO_NativeRowPredictState state;
 if(!PO_NativeRowPredict_Begin(&state,at,bytes,count))return 0;
 for(u8 row=0;row<count;++row)if(!PO_NativeRowPredict_Next(&state,to+row))return 0;
 return PO_NativeRowPredict_Next(&state,to)?0:count;
}
''')
    source=ROOT/'src/PunchOutNativeRowPredict.c';header=ROOT/'src/PunchOutNativeRowPredict.h'
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared','-I'+str(out),'-I'+str(ROOT/'src'),str(source),str(wrapper),'-o',str(out/'predict.so')],check=True)
    lib=C.CDLL(str(out/'predict.so'));call=lib.PO_NativeRowPredict_Decode
    call.argtypes=[C.c_uint16,C.c_ubyte,C.c_ubyte,C.c_ubyte,C.c_void_p];call.restype=C.c_ubyte
    memory=(C.c_ubyte*65536).in_dll(lib,'source_data');output=(C.c_ubyte*32)();destination=C.cast(C.byref(output,8),C.c_void_p)
    read_count=C.c_uint.in_dll(lib,'read_count');read_low=C.c_uint.in_dll(lib,'read_low');read_high=C.c_uint.in_dll(lib,'read_high')
    stream=lib.test_stream;stream.argtypes=[C.c_uint16,C.c_ubyte,C.c_ubyte,C.c_void_p];stream.restype=C.c_ubyte
    batch=(C.c_ubyte*144)();batch_destination=C.cast(C.byref(batch,8),C.c_void_p);host_batches=0
    rejected=0
    for index,(raw,count,selected,expected) in enumerate(queries):
        memory[0x3000:0x3000+len(raw)]=raw;output[:]=bytes([165])*32
        read_count.value=0;read_low.value=65536;read_high.value=0
        result=call(0x3000,len(raw),count,selected,destination)
        assert bool(result)==(expected is not None),('Host decode status',index,raw.hex(),count,selected,result,expected)
        assert bytes(output)==(b'\xa5'*8+expected+b'\xa5'*8 if expected is not None else b'\xa5'*32),('Host output',index)
        assert bytes(memory[0x3000:0x3000+len(raw)])==raw
        assert not read_count.value or 0x3000<=read_low.value<=read_high.value<0x3000+len(raw)
        rejected+=expected is None
        if expected is not None:
            batch[:]=b'\xa5'*144
            all_rows=b''.join(result_bytes(row) for row in decode(raw,count))
            assert stream(0x3000,len(raw),count,batch_destination)==count
            assert bytes(batch)==b'\xa5'*8+all_rows+b'\xa5'*(136-len(all_rows))
            host_batches+=1
    assert call(65535,1,1,0,destination)==0 and call(0x3000,1,1,0,None)==0
    elf=out/'predict.elf';binary=out/'predict.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-fstack-usage','-nostdlib',
        '-I'+str(out),'-I'+str(ROOT/'src'),'-Wl,--gc-sections,--relax,-u,PO_NativeRowPredict_Decode,-u,test_stream,-u,test_state_size,-e,PO_NativeRowPredict_Decode',
        str(source),str(wrapper),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0')
    mem=bytearray(65536);mem[0x5d]=255;mem[0x5e]=16
    maximum_clocks=maximum_stack=0;worst=None
    for index,(raw,count,selected,expected) in enumerate(avr_queries):
        mem[0x7ff:0x901]=b'\xa5'*258;mem[0x800:0x800+len(raw)]=raw;mem[0xaff:0xb11]=b'\xa5'*18
        registers={r:(r*13+7)&255 for r in range(2,18)}
        registers.update({24:0,25:48,22:len(raw),20:count,18:selected,16:0,17:11});final={}
        value,clocks,_,writes,reads=run(program,symbols['PO_NativeRowPredict_Decode'],mem,0,0,0,0,
            registers=registers,registers_out=final,flash=flash,hardware_stack=True)
        assert bool(value&255)==(expected is not None),('AVR decode status',index,raw.hex(),count,selected,value)
        assert mem[0xaff:0xb11]==(b'\xa5'+expected+b'\xa5' if expected is not None else b'\xa5'*18),('AVR output',index)
        assert mem[0x7ff:0x901]==b'\xa5'+raw+b'\xa5'*(257-len(raw))
        assert all(0x20<=at<0x60 or 0x1000<=at<0x1100 or 0xb00<=at<0xb10 for at in writes),('Unexpected write',index)
        assert all(0x20<=at<0x60 or 0x1000<=at<0x1100 or 0x800<=at<0x800+len(raw) for at in reads),('Unexpected read',index,[at for at in reads if not(0x20<=at<0x60 or 0x1000<=at<0x1100 or 0x800<=at<0x800+len(raw))][:8])
        assert all(final[r]==registers[r] for r in range(2,18)) and final[1]==0,('AVR ABI',index)
        assert mem[0x5d]|mem[0x5e]<<8==0x10ff
        stack=[at for at in writes if 0x1000<=at<0x1100]
        if stack:maximum_stack=max(maximum_stack,0x1100-min(stack))
        if clocks>maximum_clocks:maximum_clocks=clocks;worst=dict(index=index,bytes=len(raw),rows=count,selected=selected,valid=expected is not None)
    stream_clocks=stream_stack=0;valid=[q for q in avr_queries if q[3] is not None]
    stream_queries=rng.sample(valid,min(256,len(valid)))
    for index,(raw,count,selected,expected) in enumerate(stream_queries):
        mem[0x7ff:0x901]=b'\xa5'*258;mem[0x800:0x800+len(raw)]=raw;mem[0xaff:0xb81]=b'\xa5'*130
        registers={r:(r*13+7)&255 for r in range(2,18)}
        registers.update({24:0,25:48,22:len(raw),20:count,18:0,19:11});final={}
        value,clocks,_,writes,reads=run(program,symbols['test_stream'],mem,0,0,0,0,
            registers=registers,registers_out=final,flash=flash,hardware_stack=True)
        all_rows=b''.join(result_bytes(row) for row in decode(raw,count))
        assert value&255==count and mem[0xaff:0xb81]==b'\xa5'+all_rows+b'\xa5'*(129-len(all_rows))
        assert all(0x20<=at<0x60 or 0x1000<=at<0x1100 or 0xb00<=at<0xb80 for at in writes)
        assert all(0x20<=at<0x60 or 0x1000<=at<0x1100 or 0x800<=at<0x800+len(raw) for at in reads)
        assert all(final[r]==registers[r] for r in range(2,18)) and final[1]==0
        assert mem[0x5d]|mem[0x5e]<<8==0x10ff
        stack=[at for at in writes if 0x1000<=at<0x1100]
        if stack:stream_stack=max(stream_stack,0x1100-min(stack))
        stream_clocks=max(stream_clocks,clocks)
    value,_,_,_,_=run(program,symbols['test_state_size'],mem,0,0,0,0,flash=flash,hardware_stack=True)
    assert value&255==25
    for path in (Path(__file__),source,header,wrapper,ROOT/'tools/native_row_predict.py',ROOT/'tools/native_row_predict_packed.py',ROOT/'tools/native_row_packed.py',ROOT/'tools/pose_avr_test_cpu.py',elf):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        host_cases=len(queries),host_rejected=rejected,allocated_predictor_rows=allocated_rows,
        distinct_allocated_payloads=len(payloads),synthetic_valid_vectors=2048,synthetic_byte_streams=4096,
        avr_cases=len(avr_queries),physical_AVR_stack=True,callee_saved_registers_verified=True,
        host_complete_vector_streams=host_batches,AVR_complete_vector_streams=len(stream_queries),
        maximum_stream_vector_clocks=stream_clocks,maximum_stream_stack_bytes=stream_stack,AVR_caller_state_bytes=25,
        atomic_output_on_failure=True,input_bounds_verified=True,new_static_SRAM_bytes=0,
        maximum_decoder_clocks=maximum_clocks,maximum_decoder_stack_bytes=maximum_stack,worst_case=worst,
        linked_test_text_bytes=binary.stat().st_size,test_stream_wrapper_included=True,SPI_and_block_decode_cost_included=False,
        full_frame_budget_verified=False,seed=0x4694400,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_bindings'},indent=2))


if __name__=='__main__':main()
