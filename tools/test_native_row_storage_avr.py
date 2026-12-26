#!/usr/bin/env python3
"""Read allocated PN45 metadata through bounded C and real AVR SPI code.

Tests all logical bytes, malformed directories, cache and SPI epoch races,
output guards, physical stack and ABI. Not a complete game/frame-budget test.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import host_compiler,tool
from pose_avr_test_cpu import load,run
from test_triplet_video import Bus

ROOT=Path(__file__).resolve().parents[1]
DIRECTORY=31232+398


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--layouts',type=Path,required=True)
    parser.add_argument('--lookup',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--lto',action='store_true')
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false}\n');bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    layouts=json.loads(bind(args.layouts/'validation.json'));assert layouts['passed'] and layouts['image_ABI']=='PN45'
    for path,digest in layouts['source_bindings'].items():assert hashlib.sha256(bind(Path(path))).hexdigest()==digest
    lookup=json.loads(bind(args.lookup/'validation.json'));assert lookup['passed'] and lookup['layout_version']==1 and lookup['format']=='NR45'
    fixtures=[]
    for case in layouts['cases']:
        match=case['match'];image=bind(args.layouts/f'fight-{match:02}.bin');logical=bind(args.lookup/f'logical-{match:02}.bin')
        assert len(image)==131072 and hashlib.sha256(image).hexdigest()==case['sha256']
        fixtures.append((match,image,logical,case['native_row_lookup']['segments']))
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    wrapper=out/'host.c';wrapper.write_text('''#include <string.h>
#include "PunchOutNativeRowStorage.h"
u8 image[131072],test_epoch,fault_mode;unsigned io_calls,epoch_calls,fault_at,epoch_fault_at;
u8 *test_cache;
static void fault(void){++test_epoch;if(test_cache)memset(test_cache,205,16);}
u8 PO_NativeRowStorage_Epoch(void){
 ++epoch_calls;if(epoch_fault_at && epoch_calls==epoch_fault_at)fault();return test_epoch;
}
u8 PO_NativeRowStorage_ReadPhysical(u32 at,u8 *to,u8 n){
 ++io_calls;
 if(!n || at>=131072UL || at+n>131072UL || (u32)(u16)at+n>65536UL)return 0;
 if(fault_mode==3)return 0;
 memcpy(to,image+at,n);
 if((fault_at && io_calls==fault_at) || fault_mode==2){fault();to[0]^=128;}
 return 1;
}
u8 storage_size(void){return sizeof(PO_NativeRowStorage);}
u8 storage_error(PO_NativeRowStorage *s){return s->error;}
void invalidate(PO_NativeRowStorage *s){s->cache_valid=0;}
''')
    source=ROOT/'src/PunchOutNativeRowStorage.c';header=ROOT/'src/PunchOutNativeRowStorage.h';provider=ROOT/'src/PlayableNativeRows.c'
    flags=['-I'+str(out),'-I'+str(ROOT/'src')]
    library=out/'storage.so'
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared',*flags,'-DPO_T3_CROWD_SLOT_BYTES=704',str(source),str(wrapper),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));init=lib.PO_NativeRowStorage_Init;init.argtypes=[C.c_void_p,C.c_void_p];init.restype=C.c_ubyte
    read=lib.PO_NativeRowStorage_Read;read.argtypes=[C.c_void_p,C.c_uint16,C.c_void_p];read.restype=C.c_ubyte
    invalidate=lib.invalidate;invalidate.argtypes=[C.c_void_p]
    error=lib.storage_error;error.argtypes=[C.c_void_p];error.restype=C.c_ubyte
    memory=(C.c_ubyte*131072).in_dll(lib,'image');epoch=C.c_ubyte.in_dll(lib,'test_epoch');mode=C.c_ubyte.in_dll(lib,'fault_mode')
    io_calls=C.c_uint.in_dll(lib,'io_calls');epoch_calls=C.c_uint.in_dll(lib,'epoch_calls')
    fault_at=C.c_uint.in_dll(lib,'fault_at');epoch_fault_at=C.c_uint.in_dll(lib,'epoch_fault_at')
    state=(C.c_ubyte*80)();state_pointer=C.cast(C.byref(state,8),C.c_void_p)
    cache=(C.c_ubyte*18)();cache_pointer=C.cast(C.byref(cache,1),C.c_void_p)
    C.c_void_p.in_dll(lib,'test_cache').value=cache_pointer.value
    output=(C.c_ubyte*3)();output_pointer=C.cast(C.byref(output,1),C.c_void_p)
    state_size=lib.storage_size();assert state_size<=64
    def controls():
        mode.value=fault_at.value=epoch_fault_at.value=io_calls.value=epoch_calls.value=0
    def start(image):
        controls();memory[:]=image;state[:]=b'\xa5'*80;cache[:]=b'\xa5'*18
        ok=init(state_pointer,cache_pointer)
        assert bytes(state[:8])==b'\xa5'*8 and bytes(state[8+state_size:])==b'\xa5'*(72-state_size)
        assert cache[0]==cache[17]==165
        return ok
    def logical_byte(at,expected=None,success=True):
        output[:]=b'\xa5'*3
        ok=read(state_pointer,at,output_pointer)
        assert bool(ok)==success,(at,ok,error(state_pointer))
        assert bytes(output)==(bytes((165,expected,165)) if success else b'\xa5'*3)
        assert cache[0]==cache[17]==165
    host_bytes=host_retries=0;rng=random.Random(0x4694500)
    for match,image,logical,segments in fixtures:
        assert start(image)
        for at,value in enumerate(logical):logical_byte(at,value);host_bytes+=1
        before=io_calls.value;logical_byte(len(logical)-1,logical[-1]);assert io_calls.value==before
        for _ in range(256):
            at=rng.randrange(len(logical));logical_byte(at,logical[at]);host_bytes+=1
        for at in (0,len(logical)-1):
            invalidate(state_pointer);controls();fault_at.value=1
            logical_byte(at,logical[at]);assert epoch.value!=0 or epoch_calls.value>0;host_retries+=1
        # Cached-byte races, including cache destruction after its value load.
        for when in (1,2):
            controls();logical_byte(0,logical[0]);controls();epoch_fault_at.value=when
            logical_byte(0,logical[0]);host_retries+=1
        controls();epoch.value=255;invalidate(state_pointer);fault_at.value=1
        logical_byte(0,logical[0]);assert epoch.value==0;host_retries+=1
        invalidate(state_pointer);controls();mode.value=2
        logical_byte(0,success=False);assert error(state_pointer)==3 and io_calls.value==3
        controls();logical_byte(0,logical[0]);host_retries+=1
        invalidate(state_pointer);controls();mode.value=3
        logical_byte(0,success=False);assert error(state_pointer)==2
        controls();logical_byte(0,success=False)
        assert start(image);logical_byte(len(logical),success=False);assert error(state_pointer)==1
        print('Host allocated metadata',match,len(logical),'bytes PASS',flush=True)
    # Directed malformed image/directory/header cases. Every failed setup must
    # leave the previous caller state untouched; no speculative cache writes.
    match,valid,logical,segments=fixtures[11]
    def stream_at(offset):
        return next(p['address']+offset-p['logical'] for p in segments if p['logical']<=offset<p['logical']+p['bytes'])
    malformed=[]
    def bad(at,data):
        b=bytearray(valid);b[at:at+len(data)]=data;malformed.append(bytes(b))
    for at,data in ((32768,b'PNF0'),(DIRECTORY,b'BAD!'),(DIRECTORY+4,b'\0\4'),(DIRECTORY+6,b'\0'),
                    (DIRECTORY+6,b'\x16'),(DIRECTORY+7,b'\0\0'),(DIRECTORY+7,b'\0\x80'),
                    (DIRECTORY+9+3,b'\0\0'),(DIRECTORY+9,b'\0\0\2'),(DIRECTORY+9,(33280).to_bytes(3,'little')),
                    (DIRECTORY+9,DIRECTORY.to_bytes(3,'little')),(DIRECTORY+9,(65530).to_bytes(3,'little'))):bad(at,data)
    # Force an overlap while preserving total stream lengths.
    b=bytearray(valid);b[DIRECTORY+14:DIRECTORY+17]=b[DIRECTORY+9:DIRECTORY+12];malformed.append(bytes(b))
    for offset,data in ((0,b'BAD!'),(4,b'\x0e'),(5,b'\6'),(6,b'\1\2'),(8,b'\0\0'),(10,b'\1\0'),
                        (12,b'\0\0'),(14,b'\0\0'),(16,b'\0\0'),(19,b'\0')):
        b=bytearray(valid)
        for n,v in enumerate(data):b[stream_at(offset+n)]=v
        malformed.append(bytes(b))
    for image in malformed:
        assert not start(image);assert bytes(state)==b'\xa5'*80 and bytes(cache)==b'\xa5'*18
    # NR45 has no block-compression layer. Program bitstream validation is
    # performed independently by the predictor/lookup test.
    bad_blocks=[]
    memory[:]=valid;controls();state[:]=b'\xa5'*80;fault_at.value=1
    assert init(state_pointer,cache_pointer) and io_calls.value>1
    for fault in (2,3):
        controls();mode.value=fault;state[:]=b'\xa5'*80
        assert not init(state_pointer,cache_pointer) and bytes(state)==b'\xa5'*80
        assert io_calls.value==(3 if fault==2 else 1)
    controls()
    # Wrong compiled cache ABI cannot accept PN45.
    legacy=out/'legacy.so'
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared',*flags,str(source),str(wrapper),'-o',str(legacy)],check=True)
    old=C.CDLL(str(legacy));old_image=(C.c_ubyte*131072).in_dll(old,'image');old_image[:]=valid
    old_init=old.PO_NativeRowStorage_Init;old_init.argtypes=[C.c_void_p,C.c_void_p];old_init.restype=C.c_ubyte
    state[:]=b'\xa5'*80;assert not old_init(state_pointer,cache_pointer) and bytes(state)==b'\xa5'*80
    # Real SPI assembly, not a host copy hook, for the AVR reader.
    shim=out/'shim.c';shim.write_text('''#include "PunchOutNativeRowStorage.h"
volatile u8 po_epoch;
u8 storage_size(void){return sizeof(PO_NativeRowStorage);}
''')
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-fstack-usage','-DPO_T3_CROWD_SLOT_BYTES=704',
           '-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')]
    if args.lto:flags.append('-flto')
    compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0]
    c_only=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        compat=out/'compiler_compat.h'
        compat.write_text('#include <stdint.h>\ntypedef __int24 int24_t;\ntypedef __uint24 uint24_t;\n')
        bind(compat);c_only=['-include',str(compat)]
    objects=[]
    for path in (source,provider,ROOT/'kernel/spiram.s',shim):
        obj=out/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else c_only
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj);bind(path)
    elf=out/'storage.elf';binary=out/'storage.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',*(['-flto'] if args.lto else []),'-Wl,--gc-sections,--relax,-e,PO_NativeRowStorage_Init,-u,PO_NativeRowStorage_Read,-u,storage_size',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0')
    avr_bytes=avr_retries=0;maximum_clocks=maximum_stack=maximum_init=0;case_reports=[]
    # Fixed test buffers stay separate from the real hardware stack.
    state_at,cache_at,out_at=0x700,0x900,0xb00
    mem=bytearray(65536);mem[0x5d]=255;mem[0x5e]=16;mem[0x22]=0xb5
    data_end=symbols.get('__data_end',symbols['_edata'])&65535
    data_start=symbols.get('__data_start',data_end)&65535
    if data_end>data_start:
        mem[data_start:data_end]=flash[symbols['__data_load_start']:symbols['__data_load_end']]
    assert data_end==data_start,'Metadata reader/provider must not add initialized SRAM'
    assert symbols['__bss_end']-symbols['__bss_start']==1,'Only the test epoch byte may be static'
    epoch_at=symbols['po_epoch']&65535
    image=bytearray(valid);bus=Bus(image,mem);armed=0;corrupt_cache=False;step_fault=None;step=0;faults=0
    def io_read(at,clock):
        nonlocal armed,avr_retries,faults
        value=bus.read(at,clock)
        if at==0x4e and armed:
            if armed>0:armed-=1
            if not armed or armed<0:
                mem[epoch_at]=(mem[epoch_at]+1)&255;mem[cache_at:cache_at+16]=b'\xcd'*16
                avr_retries+=1;faults+=1;return value^128
        return value
    def hook(pc,cycles,r,m):
        nonlocal step,avr_retries,faults
        if step_fault is not None and step==step_fault:
            mem[epoch_at]=(mem[epoch_at]+1)&255;mem[cache_at:cache_at+16]=b'\xcd'*16
            avr_retries+=1;faults+=1
        step+=1
    def call(name,registers):
        nonlocal maximum_stack,step
        bus.last=None;final={};step=0
        value,clocks,steps,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=registers,
            registers_out=final,flash=flash,io_read=io_read,io_write=bus.write,instruction_hook=hook,
            hardware_stack=True,max_steps=1000000)
        assert mem[0x5d]|mem[0x5e]<<8==0x10ff
        assert all(0x20<=at<0x60 or state_at<=at<state_at+28 or cache_at<=at<cache_at+16 or at==out_at or 0xf00<=at<0x1100 for at in writes),('Unexpected write',name)
        stack=[at for at in writes if 0xf00<=at<0x1100]
        if stack:maximum_stack=max(maximum_stack,0x1100-min(stack))
        return value,clocks,steps,final
    value,_,_,_=call('storage_size',{});assert value==28
    def avr_init(data):
        nonlocal image,bus,maximum_init
        image=bytearray(data);bus=Bus(image,mem);mem[state_at-1:state_at+29]=b'\xa5'*30
        mem[cache_at-1:cache_at+17]=b'\xa5'*18
        value,clocks,steps,final=call('PO_NativeRowStorage_Init',{24:state_at&255,25:state_at>>8,22:cache_at&255,23:cache_at>>8})
        assert mem[state_at-1]==mem[state_at+28]==165 and mem[cache_at-1]==mem[cache_at+16]==165
        maximum_init=max(maximum_init,clocks)
        return value
    def avr_read(at,expected=None,success=True):
        nonlocal maximum_clocks,avr_bytes
        mem[out_at-1:out_at+2]=b'\xa5'*3
        value,clocks,steps,final=call('PO_NativeRowStorage_Read',{24:state_at&255,25:state_at>>8,22:at&255,23:at>>8,20:out_at&255,21:out_at>>8})
        assert bool(value)==success,('AVR read status',at,value,mem[state_at+27])
        assert mem[out_at-1:out_at+2]==(bytes((165,expected,165)) if success else b'\xa5'*3),('AVR metadata',at,expected,mem[out_at])
        assert mem[cache_at-1]==mem[cache_at+16]==165 and mem[state_at-1]==mem[state_at+28]==165
        maximum_clocks=max(maximum_clocks,clocks);avr_bytes+=1
        return steps
    for match,data,logical,parts in fixtures:
        assert avr_init(data)
        for at,value in enumerate(logical):avr_read(at,value)
        for _ in range(64):
            at=rng.randrange(len(logical));avr_read(at,logical[at])
        for at in (0,len(logical)-1):
            # Remove the current cache without changing the validated header.
            mem[state_at+26]=0;armed=1;avr_read(at,logical[at]);assert not armed
        assert image==data,'Reader wrote physical SPI data'
        case_reports.append(dict(match=match,logical_bytes=len(logical),segments=len(parts)))
        print('AVR physical SPI metadata',match,len(logical),'bytes PASS',flush=True)
    # Test every instruction boundary in the cache-hit path. A video IRQ can
    # destroy the cache even after its value is loaded; returned bytes must
    # still be correct and subsequent accesses must invalidate stale entries.
    match,data,logical,parts=fixtures[11];assert avr_init(data);avr_read(0,logical[0]);snapshot=bytes(mem)
    steps=avr_read(0,logical[0])
    for when in range(steps):
        mem[:]=snapshot;bus=Bus(image,mem);step_fault=when;faults=0
        avr_read(0,logical[0]);assert faults==1
        step_fault=None;avr_read(0,logical[0])
    for n in (1,4,8,16):
        assert avr_init(data);armed=n;faults=0;avr_read(0,logical[0]);assert faults>=1
    for n in (1,4,8,16,32):
        armed=n;faults=0;assert avr_init(data);assert faults>=1
    armed=-1;assert not avr_init(data);armed=0
    assert mem[state_at:state_at+28]==b'\xa5'*28
    assert avr_init(data);armed=-1;avr_read(0,success=False);armed=0
    assert mem[state_at+27]==3;avr_read(0,logical[0])
    for image_bad in malformed:
        assert not avr_init(image_bad);assert mem[state_at:state_at+28]==b'\xa5'*28
    for image_bad,at in bad_blocks:
        assert avr_init(image_bad);avr_read(at,success=False);assert mem[state_at+27]==1
    for path in (Path(__file__),header,ROOT/'src/TripletCrowdCache.h',ROOT/'src/TripletAssets.h',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/test_triplet_video.py',wrapper,elf):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        all14_allocated_images=True,format='NR45',compiler=compiler,block_compression=False,host_logical_bytes=host_bytes,host_epoch_cases=host_retries,
        malformed_setup_cases=len(malformed),malformed_LZ_cases=len(bad_blocks),default_1024_ABI_rejected=True,
        AVR_logical_queries=avr_bytes,AVR_epoch_events=avr_retries,AVR_cache_hit_instruction_fault_positions=steps,
        physical_SPI_assembly=True,physical_AVR_stack=True,output_atomic_on_failure=True,
        bounded_interrupt_retries=3,AVR_state_bytes=28,caller_cache_bytes=16,new_static_SRAM_bytes=0,
        maximum_Read_clocks=maximum_clocks,maximum_Init_clocks=maximum_init,maximum_stack_bytes=maximum_stack,
        linked_test_text_bytes=len(binary.read_bytes()),LTO=args.lto,whole_bout_pacing_verified=False,
        main_plus_IRQ_stack_watermark_verified=False,seed=0x4694500,cases=case_reports,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='source_bindings'},indent=2))


if __name__=='__main__':main()
