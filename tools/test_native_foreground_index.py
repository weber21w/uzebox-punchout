#!/usr/bin/env python3
"""Execute FG62 live-key source selection on host and actual AVR/SPI reads."""
import argparse
from collections import Counter
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import host_compiler,tool
from build_native_foreground_index import lookup
from native_cache_spi import CacheSPI
from native_foreground import render
from native_port_palette import palette as port_palette
from extract_chr_graphics import read_ines
from pack_native_packet_rows import restore
from pose_avr_test_cpu import load,run
from probe_native_foreground_supplement import decode

ROOT=Path(__file__).resolve().parents[1]


def positions(key):
    maximum=max(key[6::4])
    if key[1]:return [16-key[1]]
    if key[2]:return [232+key[2]-maximum]
    hi=232-maximum
    return sorted({16,min(96,hi),min(120,hi),hi})


def result(plan,anchor,zero):
    if plan is None:return None
    rid,origin=plan
    x=88 if rid==zero else anchor+8+origin
    return (rid,x) if 16<=x<=143 else None


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('layouts','index','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,expected=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert expected is None or actual==expected,path
        bindings[str(path.resolve())]=actual;return raw
    reports=[]
    for folder in (a.layouts,a.index):
        v=json.loads(bind(folder/'validation.json'));assert v['passed']
        for path,digest in v['source_bindings'].items():bind(Path(path),digest)
        reports.append(v)
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim=out/'index.c';shim.write_text('''#include "PunchOutNativeForegroundIndex.h"
#ifndef __AVR__
#include <string.h>
u8 image[131072],po_epoch,mode;unsigned reads,fault_at,faults;
u8 PO_NativeRowStorage_Epoch(void){return po_epoch;}
u8 PO_NativeRowStorage_ReadPhysical(u32 a,u8 *to,u8 n){
 ++reads;if(!n || a>=131072UL || a+n>131072UL || (u32)(u16)a+n>65536UL)return 0;
 memcpy(to,image+a,n);
 if(mode && reads==fault_at){++faults;if(mode>=2){++po_epoch;to[0]^=128;}return mode!=1;}
 return 1;
}
#else
volatile u8 po_epoch;
_Static_assert(sizeof(PO_NativeForegroundIndex)==22,"FG62 state ABI");
_Static_assert(sizeof(PO_NativeForegroundSelection)==3,"FG62 selection ABI");
#endif
u8 state_size(void){return sizeof(PO_NativeForegroundIndex);}
u8 selection_size(void){return sizeof(PO_NativeForegroundSelection);}
''')
    source=ROOT/'src/PunchOutNativeForegroundIndex.c';includes=['-I'+str(out),'-I'+str(ROOT/'src')]
    library=out/'index.so'
    subprocess.run([host_compiler(),'-O2','-shared','-fPIC',*includes,str(source),str(shim),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));init=lib.PO_NativeForegroundIndex_Init;find=lib.PO_NativeForegroundIndex_Find
    init.argtypes=[C.c_void_p,C.c_ubyte];init.restype=C.c_ubyte
    find.argtypes=[C.c_void_p,C.c_void_p,C.c_uint16,C.c_ubyte,C.c_void_p];find.restype=C.c_ubyte
    image_memory=(C.c_ubyte*131072).in_dll(lib,'image');epoch=C.c_ubyte.in_dll(lib,'po_epoch')
    mode=C.c_ubyte.in_dll(lib,'mode');reads=C.c_uint.in_dll(lib,'reads');fault_at=C.c_uint.in_dll(lib,'fault_at');faults=C.c_uint.in_dll(lib,'faults')
    state=(C.c_ubyte*32)();query=(C.c_ubyte*251)();answer=(C.c_ubyte*12)()
    sp=C.cast(C.byref(state,4),C.c_void_p);qp=C.cast(C.byref(query,1),C.c_void_p);ap=C.cast(C.byref(answer,4),C.c_void_p)
    host_size=lib.state_size();host_selection=lib.selection_size();assert host_size>=22 and host_selection>=3
    def controls():mode.value=0;reads.value=0;fault_at.value=0;faults.value=0
    def start(image,match,success=True):
        controls();epoch.value=77;image_memory[:]=image;state[:]=bytes((165,))*32
        assert bool(init(sp,match))==success
        assert state[:4]==[165]*4 and state[4+host_size:]==[165]*(28-host_size)
        if not success:assert bytes(state)==bytes((165,))*32
    def host_query(q,fine,want,success=None):
        query[:]=bytes((165,))*251;query[1:1+len(q)]=q;answer[:]=bytes((165,))*12
        saved=bytes(query);ok=find(sp,qp,len(q),fine,ap)
        assert bool(ok)==(want is not None if success is None else success),(q.hex(),fine,want,ok,state[25])
        assert bytes(query)==saved and answer[:4]==[165]*4 and answer[4+host_selection:]==[165]*(8-host_selection)
        if not ok:assert bytes(answer)==bytes((165,))*12;return None
        got=struct.unpack('<HB',bytes(answer[4:7]));assert got==want,(q.hex(),fine,want,got)
        return got
    fixtures=[];host_queries=host_pixels=0;avr_cases=[]
    chr_rom=read_ines(ROOT/'assets/punchout.nes').chr_rom;bind(ROOT/'assets/punchout.nes')
    for case in reports[0]['cases']:
        match=case['match'];image=bind(a.layouts/f'fight-{match:02}.bin',case['sha256'])
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));blob=bind(a.index/f'index-{match:02}.bin')
        at=layout['foreground_index']['address'];assert image[at:at+len(blob)]==blob
        packet=bytearray(layout['packed_records']['bytes'])
        for part in layout['packed_records']['segments']:packet[part['logical']:part['logical']+part['bytes']]=image[part['address']:part['address']+part['bytes']]
        records=[restore(packet,i) for i in range(layout['packed_records']['records'])];zero=records.index(bytes(22))
        groups=json.loads(bind(a.index/f'groups-{match:02}.json'));colors=port_palette(match);blue=image[32816]
        start(image,match)
        for gi,group in enumerate(groups):
            key=bytes.fromhex(group['key']);plans=lookup(blob,key)
            assert plans==[tuple(v) if v is not None else None for v in group['plans']]
            chosen=None
            for anchor in positions(key):
                for fine in range(8):
                    want=result(plans[fine],anchor,zero);q=bytes((anchor,0))+key
                    got=host_query(q,fine,want);host_queries+=1
                    if got is not None:
                        rid,x=got;canvas=bytearray((blue,))*224
                        if rid!=zero:
                            for i,v in enumerate(decode(records[rid],image[31744:32512],blue),x-24):
                                if 0<=i<224:canvas[i]=v
                                else:assert v==blue
                        expected=bytearray((blue,))*224
                        for i,v in enumerate(render(chr_rom,key,fine,colors,blue),anchor-16):
                            if 0<=i<224:expected[i]=v
                            else:assert v==blue
                        assert canvas==expected,(match,gi,anchor,fine,'source position/pixels')
                        host_pixels+=1
                        if chosen is None:chosen=(q,fine,want)
            assert chosen is not None
            avr_cases.append((match,*chosen))
            if gi%17==0:
                q,fine,want=chosen
                for shift in range(1,8):
                    qq=bytes((q[0],shift))+q[2:];ff=(fine-shift)&7
                    host_query(qq,ff,want);host_queries+=1
                    avr_cases.append((match,qq,ff,want))
        fixtures.append((match,image,layout,blob,records,groups))
        print('PASS C live index',match,len(groups),'groups',host_queries,'queries',host_pixels,'pixel/placement checks',flush=True)
    # Fault every actual read in one successful query. No interrupted lookup
    # retries against possibly overwritten query scratch.
    match,image,layout,blob,records,groups=fixtures[11];start(image,match)
    q,fine,want=next((q,f,w) for m,q,f,w in avr_cases if m==match and w is not None)
    reads.value=0;host_query(q,fine,want);query_reads=reads.value;fault_cases=0
    for fault_mode in (1,2,3):
        for at in range(1,query_reads+1):
            start(image,match);mode.value=fault_mode;reads.value=0;fault_at.value=at
            host_query(q,fine,None);assert faults.value==1 and state[25]==(2 if fault_mode==1 else 3)
            before=reads.value;mode.value=0
            if fault_mode==1:
                host_query(q,fine,None);assert reads.value==before
            else:host_query(q,fine,want)
            fault_cases+=1
    malformed=0
    base=layout['foreground_index']['address']
    for at,raw in ((0,b'BAD!'),(4,b'\0'),(5,b'\0'),(6,b'\0\0'),(8,b'\3\0'),(10,b'\0\0'),(12,b'\0\0'),(14,b'\0\0'),(16,b'\0\0'),(18,b'\0\0'),(22,b'\0'),(23,b'\1')):
        bad=bytearray(image);bad[base+at:base+at+len(raw)]=raw;start(bad,match,False);malformed+=1
    # Valid unknown semantic keys and invalid query fields must never choose
    # a nearby pose or a hash collision's source.
    start(image,match);rng=random.Random(0x4696202);unknown=0
    known={bytes.fromhex(g['key']) for g in groups}
    while unknown<256:
        qq=bytearray(q);qq[6]=rng.randrange(256)
        if bytes(qq[2:]) in known:continue
        host_query(qq,fine,None);assert state[25]==0;unknown+=1
    # Link the production SPI provider and unchanged kernel assembly reader.
    compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        (out/'compat.h').write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        compat=['-include',str(out/'compat.h')];bind(out/'compat.h')
    objects=[];flags=['-mmcu=atmega644','-Os','-flto','-ffunction-sections','-fdata-sections',*includes,'-I'+str(ROOT/'kernel')]
    for path in (source,ROOT/'src/PlayableNativeRows.c',ROOT/'kernel/spiram.s',shim):
        obj=out/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else compat
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj)
    elf,binary=out/'index.elf',out/'index.bin'
    roots=['PO_NativeForegroundIndex_Init','PO_NativeForegroundIndex_Find','state_size','selection_size']
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-flto','-Wl,--gc-sections,--relax',
        *['-Wl,-u,'+n for n in roots],*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');mem=bytearray(65536)
    mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
    epoch_at=symbols['po_epoch']&65535;state_at=0x640;key_at=0x800;out_at=0x700
    max_stack=0;min_gap=999999;clocks_sum=0;max_clocks=0;avr_queries=0;last=None;fault=False;triggered=False
    def call(name,args):
        nonlocal max_stack,min_gap,triggered
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs);regs.update(args);final={}
        def read(at,clock):
            nonlocal triggered
            v=bus.read(at,clock)
            if fault and at==0x4e and not triggered:
                triggered=True;mem[epoch_at]=(mem[epoch_at]+1)&255;v^=128
            return v
        value,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,
            flash=flash,hardware_stack=True,io_read=read,io_write=bus.write,max_steps=500000)
        assert final[1]==0 and all(final[i]==v for i,v in saved.items() if i not in args)
        assert mem[0x5d]|mem[0x5e]<<8==4351 and bus.port&16 and bus.pending is None
        allowed=lambda at:0x20<=at<0x60 or state_at<=at<state_at+22 or out_at<=at<out_at+3 or 0x1000<=at<=4351
        assert all(allowed(at) for at in writes),(name,[hex(at) for at in writes if not allowed(at)])
        stack=[at for at in writes if at>=0x1000];max_stack=max(max_stack,4352-min(stack) if stack else 0)
        min_gap=min(min_gap,bus.minimum_read_gap);assert not bus.stores
        return value,clocks
    for match,q,fine,want in avr_cases:
        if match!=last:
            image=fixtures[match][1];bus=CacheSPI(bytearray(image),mem);mem[epoch_at]=77;mem[state_at-1:state_at+23]=b'\xa5'*24
            assert call('PO_NativeForegroundIndex_Init',{24:state_at&255,25:state_at>>8,22:match})[0]
            assert call('state_size',{})[0]==22 and call('selection_size',{})[0]==3
            last=match
        mem[key_at:key_at+len(q)]=q;mem[out_at-1:out_at+4]=b'\xa5'*5
        args={24:state_at&255,25:state_at>>8,22:key_at&255,23:key_at>>8,20:len(q),21:0,18:fine,16:out_at&255,17:out_at>>8}
        ok,clocks=call('PO_NativeForegroundIndex_Find',args);assert ok and struct.unpack('<HB',mem[out_at:out_at+3])==want,(match,q.hex(),fine,want,ok,mem[state_at+21])
        assert mem[out_at-1]==mem[out_at+3]==mem[state_at-1]==mem[state_at+22]==165
        assert bytes(mem[key_at:key_at+len(q)])==q
        clocks_sum+=clocks;max_clocks=max(max_clocks,clocks);avr_queries+=1
    # Completed-transfer epoch fault must not publish a partially decoded ID.
    fault=True;triggered=False;mem[out_at-1:out_at+4]=b'\xa5'*5
    assert not call('PO_NativeForegroundIndex_Find',args)[0] and triggered and mem[state_at+21]==3
    assert mem[out_at-1:out_at+4]==b'\xa5'*5
    for path in (Path(__file__),source,ROOT/'src/PunchOutNativeForegroundIndex.h',ROOT/'src/PunchOutNativeForeground.h',
        ROOT/'src/PlayableNativeRows.c',ROOT/'kernel/spiram.s',ROOT/'tools/native_foreground.py',
        ROOT/'tools/build_native_foreground_index.py',ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py',
        shim,stub,library,elf,binary):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],
        host_queries=host_queries,host_pixel_placement_checks=host_pixels,host_transfer_fault_cases=fault_cases,
        malformed_header_rejections=malformed,strict_unknown_keys=unknown,AVR_queries=avr_queries,AVR_profiles=14,
        real_completed_SPI_reads=True,SPI_writes=0,minimum_SPI_read_gap=min_gap,
        C_lookup=True,assembly_key_generator_tested_separately=True,maximum_component_stack_bytes=max_stack,
        AVR_lookup_total_clocks=clocks_sum,AVR_lookup_maximum_clocks=max_clocks,state_bytes=22,
        whole_game_preparation_deadline_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS native FG62 C/SPI resolver',host_queries,'host;',avr_queries,'AVR',flush=True)


if __name__=='__main__':main()
