#!/usr/bin/env python3
"""Execute both hybrid entries, mask handoff and geometry planner on AVR.

This is a pixel-body/protocol component. Real mixer integration, source cache,
field alignment, loader, gameplay and cartridge packaging remain separate.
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
from generate_triplet_pixels import resident_generate
from native_direct_masked import hybrid,masks
from pose_avr_test_cpu import load,run
from test_native_packet_raster import TimedSPI

ROOT=Path(__file__).resolve().parents[1]


class Span(C.Structure):
    _fields_=[('address',C.c_uint32),('prefix',C.c_ubyte),('length',C.c_ubyte)]
class Plan(C.Structure):
    _fields_=[('address',C.c_uint32),('kind',C.c_ubyte),('code',C.c_ubyte)]


def window(code):
    if code==253:return 22,0
    prefix=0;n=22
    while code>=n:code-=n;n-=1;prefix+=1
    return prefix,code+1


def expected_plan(address,prefix,length,x,start,wide):
    def valid(at,n):return 0<=at<131072 and at+n<=131072 and (at&65535)+n<=65536
    if not 16<=x<=143 or wide not in (0,1) or not (0<=start<=64 if wide else 0<=start<=48) or not 0<=prefix<=22 or not 0<=length<=22-prefix:
        return None
    if not length:return (0,4,21) if prefix==22 and not address else None
    if not valid(address,length):return None
    if prefix==0 and length==22:return address,1,21
    omitted=set(range(start+4,start+32)) if wide else set(range(start+20,start+48))
    if prefix+length<=19 and omitted<=set(range(x,x+64)) and valid(address-prefix,19):
        return address-prefix,2,prefix*(45-prefix)//2+length-1
    return address,3,21


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    code,report=hybrid();baseline=resident_generate()[1]
    # The77-clock font preserves r0:r1, which now hold the old line base.
    # Replace the existing3-instruction swap with receive+two MOVWs. Restore
    # r1 only after this engine-level handoff, before the test's C-style return.
    code[-1:]=[' call font_77',' in r2,SPDR',' movw r12,r4',' movw r4,r0',
        '.global handoff_done','handoff_done:',' clr r1',' ret']
    assert all(value['video_output_cycles']==baseline['video_output_cycles'] for value in report.values())
    lines=['.equ META,0x580','.equ KOFLAG,0x586','.equ GAP,0x587','.equ VIDEO,0x08','.equ SPDR,0x2e',
        '.equ PORTA,0x02','.equ GPIOR0,0x1e','.equ GPIOR1,0x2a','.equ GPIOR2,0x2b',*code,
        '.global font_77','font_77:','.rept 73',' nop','.endr',' ret',
        # In the real mixer these13 clocks replace5+8 padding clocks, and
        # the final3 replace its other padding while restoring the field gap.
        '.global mask_mixer','mask_mixer:',' mov r30,r2',' ldi r31,hi8(mask_table)',
        ' lpm r6,Z',' inc r31',' lpm r7,Z',' inc r31',' lpm r8,Z',
        ' lds r0,GAP',' out GPIOR2,r0','.global mask_mixer_done','mask_mixer_done:',' ret',
        '.balign 256','.global mask_table','mask_table:']
    table=masks();assert len(table)==768
    for at in range(0,len(table),16):lines.append('.byte '+','.join(map(str,table[at:at+16])))
    source=out/'hybrid.S';source.write_text('\n'.join(lines)+'\n')
    elf,binary=out/'hybrid.elf',out/'hybrid.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,-e,hybrid_test',str(source),'-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');rng=random.Random(0x4695601)
    assert symbols['mask_table']%256==0
    counts={'masked':0,'full':0};minimum_gap=999999
    fixtures=[]
    for code in range(254):
        prefix,length=window(code)
        for bank in range(2):
            for wide in range(2):
                start=rng.randrange(65 if wide else 49)
                lo,hi=(max(16,start-32),start+4) if wide else (max(16,start-16),start+20)
                x=rng.randrange(lo,hi+1) if lo<=hi else rng.randrange(16,144)
                address=bank*65536+rng.randrange(0x1000,0x8000)
                plan=expected_plan(address+prefix,prefix,length,x,start,wide) if length else None
                masked=bool(plan and plan[1]==2)
                fixtures.append((masked,prefix,length,x,start,wide,bank,address&65535,80+rng.randrange(144),rng.choice((0,7))))
    # Both KO paths and every body Y, plus all wide cursors, banks, and legal
    # boundary reads. These include direct-strip edge and middle masks.
    for y in range(80,224):
        for flag in (0,7):
            masked=bool(y&1);wide=bool(y&2);start=y%65 if wide else y%49
            lo,hi=(max(16,start-32),start+4) if wide else (max(16,start-16),start+20)
            masked=masked and lo<=hi
            x=rng.randrange(lo,hi+1) if masked else rng.randrange(16,144)
            fixtures.append((masked,3,13,x,start,wide,y&1,65517 if masked else 65514,y,flag))
    for trial,(masked,prefix,length,x,start,wide,bank,address,y,flag) in enumerate(fixtures):
        mem=bytearray(rng.randbytes(65536));image=bytearray(rng.randbytes(131072));base=0x900;other=0xa00
        mem[0x22]=0xa5&~16;blue=rng.randrange(256);mem[0x586]=flag
        for page in (1,2,3):mem[(page<<8)]=blue
        gap=176-start if wide else 0;mem[0x4b]=gap;mem[0x587]=gap
        # Reproduce the preceding mixer's four clears exactly.
        mem[other+start:other+start+4]=bytes((blue,))*4
        raw=bytearray(22)
        if length:raw[prefix:prefix+length]=rng.randbytes(length)
        if masked:
            assert prefix+length<=19
            source_code=prefix*(45-prefix)//2+length-1
            image[bank*65536+address+prefix:bank*65536+address+prefix+length]=raw[prefix:prefix+length]
        else:
            source_code=21;image[bank*65536+address:bank*65536+address+22]=raw
        command=rng.randrange(0x9000,0xe000);header=rng.randbytes(9)+bytes((rng.randrange(254),))
        image[65536+command:65536+command+10]=header
        mask=[table[page*256+source_code] for page in range(3)]
        regs={3:0,4:other&255,5:other>>8,6:mask[0],7:mask[1],8:mask[2],10:y,11:blue,
            12:base&255,13:base>>8,14:command&255,15:command>>8,16:rng.randrange(256),
            17:rng.randrange(256),18:255,23:bank,24:address&255,25:address>>8,
            26:(other+x)&255,27:(other+x)>>8,28:base&255,29:base>>8,
            30:(other+start+4)&255,31:(other+start+4)>>8}
        before=bytes(mem);bus=TimedSPI(image,mem);bus.phase=1;bus.last_write=-16;video=[];final={};boundary=[];handoff=[];body_regs={}
        def write(at,value,cycle):
            bus.write(at,value,cycle)
            if at==0x28:video.append((cycle,value))
        _,cycles,_,writes,_=run(program,symbols['hybrid_test'],mem,0,0,0,0,registers=regs,
            registers_out=final,preserved_registers=(),flash=flash,
            instruction_hook=lambda at,c,r,*rest:(boundary.append(c),body_regs.update(enumerate(r))) if at==symbols['hybrid_done'] else handoff.append(c) if at==symbols['handoff_done'] else None,
            io_read=bus.read,io_write=write)
        expected_times=baseline['video_output_cycles']+[1521]
        assert boundary==[1523] and handoff==[1607] and cycles==1612 and [c for c,v in video]==expected_times,('timestamps',trial,cycles,
            [(i,a,b) for i,(a,b) in enumerate(zip([c for c,v in video],expected_times)) if a!=b][:12],len(video))
        expected=[blue]*8+list(before[base:base+224])+[blue]*8+[0]
        if not flag and 145<=y<=151:
            ko=0x87 if y in (145,151) else 0x33
            expected[208:216]=[regs[17] if ko>>bit&1 else regs[16] for bit in range(8)]
        assert [v for c,v in video]==expected,('video',trial,y,flag,masked,start,
            [(i,a,b) for i,(a,b) in enumerate(zip([v for c,v in video],expected)) if a!=b][:12])
        rgb=bytes(before[(page<<8)+value] for value in raw[:21] for page in (1,2,3))+bytes((raw[21]^blue,))
        expected_next=bytearray(before[other:other+224])
        if wide:
            expected_next[start+4:start+32]=bytes((blue,))*28;expected_next[208:224]=bytes((blue,))*16
        else:expected_next[start+4:start+48]=bytes((blue,))*44
        expected_next[x:x+64]=rgb
        assert mem[other:other+224]==expected_next,('erase/RGB',trial,masked,x,start,wide)
        assert mem[base+96:base+208]==bytes((blue,))*112
        assert mem[0x3e]==header[0] and mem[0x4a]==header[1] and mem[0x580]==header[2]
        assert bytes(body_regs[i] for i in (6,7,8,24,25,23))==header[3:9],('prefetch',trial,masked,
            list(bytes(body_regs[i] for i in (6,7,8,24,25,23))),list(header[3:9]))
        assert body_regs[0]|body_regs[1]<<8==base
        assert body_regs[28]|body_regs[29]<<8==base+224
        for reg in (3,4,5,10,11,12,13,14,15,16,17):assert body_regs[reg]==regs[reg],('ABI',trial,reg)
        assert final[12]|final[13]<<8==other and final[4]|final[5]<<8==base and final[2]==header[9]
        assert not bus.port&16
        mixer_regs={}
        _,mixer_clocks,*_=run(program,symbols['mask_mixer'],mem,0,0,0,0,registers={2:final[2]},
            registers_out=mixer_regs,preserved_registers=(),flash=flash,stop_pc=symbols['mask_mixer_done'],
            io_read=lambda at,c:mem[at],io_write=lambda at,v,c:None)
        assert mixer_clocks==16 and bytes(mixer_regs[i] for i in (6,7,8))==bytes(table[page*256+header[9]] for page in range(3))
        assert mem[0x4b]==gap
        assert not bus.port&16 and bus.pending is None
        assert all(at in (0x4e,0x22,0x28,0x3e,0x4a,0x4b,0x580) or base<=at<base+224 or other<=at<other+224 for at in writes)
        minimum_gap=min(minimum_gap,bus.minimum_read_gap);counts['masked' if masked else 'full']+=1
    print('PASS hybrid AVR pixels',len(fixtures),counts,flush=True)
    # Real C classification, independently checked by set containment.
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;\n')
    planner=ROOT/'src/PunchOutNativeDirectRaster.c';library=out/'plan.so'
    includes=['-I'+str(out),'-I'+str(ROOT/'src')]
    subprocess.run([host_compiler(),'-O2','-shared','-fPIC',*includes,str(planner),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));plan=lib.PO_NativeDirectRaster_Plan
    plan.argtypes=[C.POINTER(Span),C.c_ubyte,C.c_ubyte,C.c_ubyte,C.POINTER(Plan)];plan.restype=C.c_ubyte
    planner_fixtures=[];host_queries=0
    for code in range(254):
        prefix,length=window(code)
        for x in range(16,144):
            for start,wide in (*((n,0) for n in range(49)),*((n,1) for n in range(65))):
                address=0x9000 if length else 0;source_span=Span(address,prefix,length);to=Plan()
                result=expected_plan(address,prefix,length,x,start,wide)
                assert plan(C.byref(source_span),x,start,wide,C.byref(to))
                assert (to.address,to.kind,to.code)==result
                host_queries+=1
                if x in (16,32,48,64,68,69,80,143) and start in (48,64):
                    planner_fixtures.append((address,prefix,length,x,start,wide,result))
    for _ in range(4096):
        address=rng.choice((0,1,65514,65517,65535,65536,131050,131053,131071,131072))
        prefix=rng.randrange(24);length=rng.randrange(24);x=rng.randrange(256);start=rng.randrange(45,68);wide=rng.randrange(3)
        wanted=expected_plan(address,prefix,length,x,start,wide);source_span=Span(address,prefix,length)
        buffer=(C.c_ubyte*16)(*([165]*16));to=C.cast(C.byref(buffer,4),C.POINTER(Plan))
        ok=plan(C.byref(source_span),x,start,wide,to)
        assert bool(ok)==(wanted is not None)
        if wanted is None:assert bytes(buffer)==b'\xa5'*16
        else:assert (to.contents.address,to.contents.kind,to.contents.code)==wanted
        planner_fixtures.append((address,prefix,length,x,start,wide,wanted));host_queries+=1
    compat=[];compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        (out/'compat.h').write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        compat=['-include',str(out/'compat.h')];bind(out/'compat.h')
    plan_elf,plan_bin=out/'plan.elf',out/'plan.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-nostdlib',*compat,*includes,
        '-Wl,-e,PO_NativeDirectRaster_Plan',str(planner),'-lgcc','-o',str(plan_elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(plan_elf),str(plan_bin)],check=True)
    plan_program,plan_symbols=load(plan_elf);plan_flash=plan_bin.read_bytes().ljust(65536,b'\0')
    max_clocks=max_stack=0;avr_queries=0
    for address,prefix,length,x,start,wide,wanted in rng.sample(planner_fixtures,1024):
        mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
        raw=struct.pack('<IBB',address,prefix,length);mem[0x77f:0x787]=b'\xa5'+raw+b'\xa5';mem[0xaff:0xb07]=b'\xa5'*8
        args={24:0x80,25:7,22:x,20:start,18:wide,16:0,17:11}
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs);regs.update(args);final={}
        value,clocks,_,writes,_=run(plan_program,plan_symbols['PO_NativeDirectRaster_Plan'],mem,0,0,0,0,
            registers=regs,registers_out=final,flash=plan_flash,hardware_stack=True)
        assert bool(value)==(wanted is not None) and final[1]==0
        assert all(final[i]==v for i,v in saved.items() if i not in args)
        assert mem[0x77f:0x787]==b'\xa5'+raw+b'\xa5'
        assert mem[0xaff:0xb07]==(b'\xa5'+struct.pack('<IBB',*wanted)+b'\xa5' if wanted else b'\xa5'*8)
        assert mem[0x5d]|mem[0x5e]<<8==4351
        assert all(0x20<=at<0x60 or 0xb00<=at<0xb06 or 0xf00<=at<=4351 for at in writes)
        stack=[at for at in writes if at>=0xf00];max_stack=max(max_stack,4352-min(stack) if stack else 0)
        max_clocks=max(max_clocks,clocks);avr_queries+=1
    for path in (source,elf,binary,plan_elf,plan_bin,library,out/'uzebox.h',Path(__file__),planner,
        ROOT/'src/PunchOutNativeDirectRaster.h',ROOT/'src/PunchOutNativeDirectRecords.h',
        ROOT/'tools/native_direct_masked.py',ROOT/'tools/generate_triplet_pixels.py',ROOT/'tools/native_mac_strip.py',
        ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/test_native_packet_raster.py'):bind(path)
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=compiler,
        pixel_body_cases=len(fixtures),paths=counts,trim_windows=254,both_SPI_banks=True,
        exact_pixels_erase_ABI=True,pixel_body_clocks=1523,unchanged_pixel_timestamps=True,
        minimum_SPI_read_gap=minimum_gap,pending_trim_across_font=True,font_stub_clocks=77,
        post_font_receive_and_swap_clocks=3,mixer_padding_replacement_clocks=16,
        actual_mixer_integrated=False,complete_ISR_timing_verified=False,
        host_planner_queries=host_queries,AVR_planner_queries=avr_queries,
        maximum_planner_clocks=max_clocks,maximum_planner_stack_bytes=max_stack,
        pixel_component_bytes=binary.stat().st_size,planner_component_bytes=plan_bin.stat().st_size,
        cache_implemented=False,source_bindings=bindings)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS hybrid planner',host_queries,avr_queries,flush=True)


if __name__=='__main__':main()
