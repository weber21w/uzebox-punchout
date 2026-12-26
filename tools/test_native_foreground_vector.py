#!/usr/bin/env python3
"""Differential all-fine vectors against single-row selection and AVR decode."""
import argparse,ctypes as C,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import host_compiler,tool
from build_native_foreground_index import encode_vector,lookup,decode_vector
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
from test_native_foreground_index import positions,result

ROOT=Path(__file__).resolve().parents[1]
class Selection(C.Structure):_fields_=[('record',C.c_uint16),('x',C.c_ubyte)]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('layouts','index','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or h==expected,path
        bindings[str(path.resolve())]=h;return raw
    reports=[]
    for folder in (a.layouts,a.index):
        v=json.loads(bind(folder/'validation.json'));assert v['passed']
        for path,h in v['source_bindings'].items():bind(Path(path),h)
        reports.append(v)
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim=out/'vector.c';shim.write_text('''#include "PunchOutNativeForegroundVector.h"
#ifndef __AVR__
#include <string.h>
u8 image[131072],po_epoch,mode;unsigned reads,fault_at,faults;
u8 PO_NativeRowStorage_Epoch(void){return po_epoch;}
u8 PO_NativeRowStorage_ReadPhysical(u32 a,u8 *to,u8 n){
 ++reads;if(!n || a>=131072UL || a+n>131072UL || (u32)(u16)a+n>65536UL)return 0;
 memcpy(to,image+a,n);if(mode && reads==fault_at){++faults;if(mode>=2){++po_epoch;to[0]^=128;}return mode!=1;}return 1;
}
#else
volatile u8 po_epoch;
#endif
u8 state_size(void){return sizeof(PO_NativeForegroundIndex);}
''')
    files=[ROOT/'src'/n for n in ('PunchOutNativeForegroundIndex.c','PunchOutNativeForegroundVector.c','PunchOutNativeForegroundVectorDecode.c')]
    includes=['-I'+str(out),'-I'+str(ROOT/'src')];library=out/'vector.so'
    for path in [Path(__file__),*files,ROOT/'src/NativeForegroundVectorDecode.s',ROOT/'src/NativeForegroundVectorABI.c',ROOT/'src/PunchOutNativeForegroundVector.h']:bind(path)
    subprocess.run([host_compiler(),'-O2','-shared','-fPIC',*includes,*map(str,files),str(shim),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));init=lib.PO_NativeForegroundIndex_Init;single=lib.PO_NativeForegroundIndex_Find
    find=lib.PO_NativeForegroundVector_Find;decode=lib.PO_NativeForegroundVector_Decode
    init.argtypes=[C.c_void_p,C.c_ubyte];single.argtypes=[C.c_void_p,C.c_void_p,C.c_uint16,C.c_ubyte,C.c_void_p]
    find.argtypes=[C.c_void_p,C.c_void_p,C.c_uint16,C.c_void_p];decode.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p,C.c_ubyte,C.c_void_p]
    for fn in (init,single,find,decode):fn.restype=C.c_ubyte
    memory=(C.c_ubyte*131072).in_dll(lib,'image');epoch=C.c_ubyte.in_dll(lib,'po_epoch');mode=C.c_ubyte.in_dll(lib,'mode')
    reads=C.c_uint.in_dll(lib,'reads');fault_at=C.c_uint.in_dll(lib,'fault_at');faults=C.c_uint.in_dll(lib,'faults')
    state=(C.c_ubyte*32)();sp=C.cast(C.byref(state,4),C.c_void_p);keybuf=(C.c_ubyte*249)();payload=(C.c_ubyte*32)()
    answer=(Selection*8)();one=Selection();rng=random.Random(0x4696301);fixtures=[];decoder_cases=[];spi_cases=[];host_queries=0
    def start(image,match):
        memory[:]=image;epoch.value=77;mode.value=0;reads.value=0;fault_at.value=0;faults.value=0
        state[:]=bytes((165,))*32;assert init(sp,match)
        return bytes(state[4:26])
    def checked_host(q,plans,zero):
        nonlocal host_queries
        keybuf[:len(q)]=q;C.memset(answer,165,C.sizeof(answer));before=C.string_at(answer,C.sizeof(answer))
        got=find(sp,keybuf,len(q),answer);expected=[result(plans[(fine+q[1])&7],q[0],zero) for fine in range(8)]
        mask=sum(1<<i for i,v in enumerate(expected) if v is not None);assert got==mask,(q.hex(),expected,got)
        for fine,want in enumerate(expected):
            ok=single(sp,keybuf,len(q),fine,C.byref(one));assert bool(ok)==(want is not None)
            if want is not None:assert (one.record,one.x)==want
        if mask:assert [(v.record,v.x) for v in answer]==[v if v is not None else (65535,0) for v in expected]
        else:assert C.string_at(answer,C.sizeof(answer))==before
        host_queries+=1
        return mask,[(v.record,v.x) for v in answer] if mask else None
    for case in reports[0]['cases']:
        match=case['match'];image=bind(a.layouts/f'fight-{match:02}.bin',case['sha256'])
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));blob=bind(a.index/f'index-{match:02}.bin')
        groups=json.loads(bind(a.index/f'groups-{match:02}.json'));saved=start(image,match);zero=int.from_bytes(image[32792:32796],'little')
        fixtures.append((image,layout))
        for gi,g in enumerate(groups):
            key=bytes.fromhex(g['key']);plans=lookup(blob,key);raw=encode_vector(plans,blob[5])
            for anchor in positions(key):
                for shift in (0,7):checked_host(bytes((anchor,shift))+key,plans,zero)
            anchor=positions(key)[min(1,len(positions(key))-1)]
            for shift in (0,7):decoder_cases.append((saved,bytes((anchor,shift)),raw,None))
            if gi<12:
                q=bytes((anchor,0))+key;mask,want=checked_host(q,plans,zero);spi_cases.append((match,q,mask,want))
        print('PASS vector host',match,len(groups),'groups',flush=True)
    # Generic format coverage, all bit/origin widths, sparse masks and same-ID mode.
    for bits in range(1,17):
        rows=min(65535,1<<bits);zero=rows//2
        for width in range(9):
            for mask in (1,0x55,255):
                for same in (False,True):
                    base=-128 if width==8 else rng.randrange(-128,128-(1<<width)+1)
                    plans=[(zero if same else rng.randrange(rows),base+(rng.randrange(1<<width) if width else 0)) if mask>>i&1 else None for i in range(8)]
                    raw=encode_vector(plans,bits);saved=bytearray(22);struct.pack_into('<HH',saved,12,rows,1);struct.pack_into('<H',saved,16,zero);saved[18]=bits
                    decoder_cases.append((bytes(saved),bytes((rng.randrange(9,240),rng.randrange(8))),raw,None))
    base=decoder_cases[0]
    for n in range(4,len(base[2])):decoder_cases.append((base[0],base[1],base[2][:n],None))
    decoder_cases.append((base[0],base[1],bytes((255,0,0,0)),None))
    for _ in range(512):
        saved,key,raw,_=base;raw=bytearray(raw);raw[rng.randrange(len(raw))]^=1<<rng.randrange(8)
        decoder_cases.append((saved,key,bytes(raw),None))
    for n in (0,1,2,3,28):decoder_cases.append((base[0],base[1],bytes(n),None))
    for null in ('state','key','payload','output'):decoder_cases.append((*base[:3],null))
    for e in (1,2,3):
        changed=bytearray(base[0]);changed[21]=e;decoder_cases.append((bytes(changed),base[1],base[2],None))
    # Each transfer failure must leave all eight results unchanged.
    image,_=fixtures[11];start(image,11);q=next(q for m,q,mask,want in spi_cases if m==11 and mask)
    keybuf[:len(q)]=q;reads.value=0;assert find(sp,keybuf,len(q),answer);count=reads.value;fault_cases=0
    for kind in (1,2,3):
        for at in range(1,count+1):
            start(image,11);reads.value=0;mode.value=kind;fault_at.value=at;C.memset(answer,165,C.sizeof(answer))
            assert not find(sp,keybuf,len(q),answer) and faults.value==1 and state[25]==(2 if kind==1 else 3)
            assert C.string_at(answer,C.sizeof(answer))==bytes((165,))*C.sizeof(answer);fault_cases+=1
    compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        (out/'compat.h').write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n');compat=['-include',str(out/'compat.h')];bind(out/'compat.h')
    objects=[];flags=['-mmcu=atmega644','-Os','-flto','-ffunction-sections','-fdata-sections',*includes,'-I'+str(ROOT/'kernel')]
    for path in [*files,ROOT/'src/NativeForegroundVectorDecode.s',ROOT/'src/NativeForegroundVectorABI.c',ROOT/'src/PlayableNativeRows.c',ROOT/'kernel/spiram.s',shim]:
        obj=out/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else [*compat,*(['-DPO_NativeForegroundVector_Decode=PO_NativeForegroundVector_DecodeReference'] if path.name=='PunchOutNativeForegroundVectorDecode.c' else [])]
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj)
    elf,binary=out/'vector.elf',out/'vector.bin';roots=['PO_NativeForegroundIndex_Init','PO_NativeForegroundVector_Find','PO_NativeForegroundVector_Decode','PO_NativeForegroundVector_DecodeReference']
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-flto','-Wl,--gc-sections,--relax',*['-Wl,-u,'+n for n in roots],*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');mem=bytearray(65536);mem[0x22]=0xb5
    state_at,key_at,raw_at,dest=0x640,0x800,0x900,0xa00;epoch_at=symbols['po_epoch']&65535
    maximum_stack=0;clocks=[0,0];maxima=[0,0];minimum_gap=999999
    def call(name,args,bus=None):
        nonlocal maximum_stack,minimum_gap
        mem[0x5d:0x5f]=(4351).to_bytes(2,'little');regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};regs.update(args);saved={i:regs[i] for i in (*range(2,18),28,29)};final={}
        v,c,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,
            io_read=bus.read if bus else None,io_write=bus.write if bus else None,max_steps=500000)
        assert final[1]==0 and all(final[i]==x for i,x in saved.items()) and mem[0x5d]|mem[0x5e]<<8==4351
        assert all(0x20<=at<0x60 or state_at<=at<state_at+22 or dest<=at<dest+24 or 0x1000<=at<=4351 for at in writes),(name,writes)
        stack=[at for at in writes if at>=0x1000];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        if bus:minimum_gap=min(minimum_gap,bus.minimum_read_gap);assert bus.port&16 and bus.pending is None and not bus.stores
        return v,c
    for i,(saved,key,raw,null) in enumerate(decoder_cases):
        state[4:26]=saved;keybuf[:len(key)]=key;payload[:len(raw)]=raw;C.memset(answer,165,C.sizeof(answer))
        expected_mask=decode(None if null=='state' else sp,None if null=='key' else keybuf,None if null=='payload' else payload,len(raw),None if null=='output' else answer)
        expected_state=bytes(state[4:26]);expected_rows=[(v.record,v.x) for v in answer];expected_output=bytes(v for rid,x in expected_rows for v in (rid&255,rid>>8,x)) if expected_mask else bytes((165,))*24
        for variant,name in enumerate(('PO_NativeForegroundVector_Decode','PO_NativeForegroundVector_DecodeReference')):
            mem[state_at:state_at+22]=saved;mem[key_at:key_at+len(key)]=key;mem[raw_at:raw_at+len(raw)]=raw;mem[dest-1:dest+25]=bytes((165,))*26
            sa=0 if null=='state' else state_at;ka=0 if null=='key' else key_at;ra=0 if null=='payload' else raw_at;oa=0 if null=='output' else dest
            args={24:sa&255,25:sa>>8,22:ka&255,23:ka>>8,20:ra&255,21:ra>>8,18:len(raw),16:oa&255,17:oa>>8}
            mask,c=call(name,args);assert mask==expected_mask and bytes(mem[state_at:state_at+22])==expected_state,(i,name,'mask/state',mask,expected_mask)
            assert bytes(mem[dest:dest+24])==expected_output and mem[dest-1]==mem[dest+24]==165,(i,name,'rows',list(mem[dest:dest+24]),list(expected_output))
            clocks[variant]+=c;maxima[variant]=max(maxima[variant],c)
        if i%1024==1023:print('PASS ASM/C vector payloads',i+1,flush=True)
    spi_clocks=0;last=None
    for match,q,mask,want in spi_cases:
        if match!=last:
            bus=CacheSPI(bytearray(fixtures[match][0]),mem);mem[epoch_at]=77
            assert call('PO_NativeForegroundIndex_Init',{24:state_at&255,25:state_at>>8,22:match},bus)[0];last=match
        mem[key_at:key_at+len(q)]=q;mem[dest-1:dest+25]=bytes((165,))*26
        got,c=call('PO_NativeForegroundVector_Find',{24:state_at&255,25:state_at>>8,22:key_at&255,23:key_at>>8,20:len(q),21:0,18:dest&255,19:dest>>8},bus)
        assert got==mask
        expected_output=bytes(v for rid,x in want for v in (rid&255,rid>>8,x)) if mask else bytes((165,))*24
        assert bytes(mem[dest:dest+24])==expected_output;spi_clocks+=c
    for path in [stub,shim,library,elf,binary,ROOT/'src/PunchOutNativeForegroundIndex.h',ROOT/'src/PlayableNativeRows.c',ROOT/'kernel/spiram.s',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/build_native_foreground_index.py']:bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],
        host_vector_queries=host_queries,host_single_equivalences=host_queries*8,decoder_differentials=len(decoder_cases),
        vector_SPI_queries=len(spi_cases),profiles=14,transfer_fault_cases=fault_cases,minimum_SPI_read_gap=minimum_gap,
        assembly_decoder=True,matching_lookup_still_C=True,decoder_clocks=clocks,decoder_maximum_clocks=maxima,
        maximum_component_stack_bytes=maximum_stack,vector_SPI_clocks=spi_clocks,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS foreground vectors',report['decoder_differentials'],clocks,flush=True)

if __name__=='__main__':main()
