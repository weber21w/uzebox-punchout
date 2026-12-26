#!/usr/bin/env python3
"""Prove foreground-key event intervals on AVR, fuzz, and ROM display OAM."""
import argparse
from collections import Counter
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import subprocess

from avr_tools import host_compiler,tool
from capture_native_display import metadata,unpack
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]


class Source(C.Structure):
    _fields_=[('oam',C.POINTER(C.c_ubyte)),*[(n,C.c_ubyte) for n in ('y','height','low','high','match','scroll')]]


def expected(oam,height):
    result=bytearray(18);result[0]=1
    for i in range(3,64):
        sy,_,_,x=oam[i*4:i*4+4]
        if not 8<x<240:continue
        for y in range(sy+1,sy+height+2,8):
            if 80<=y<224:result[(y-80)//8]|=1<<((y-80)&7)
    return bytes(result)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('captures','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,expected=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert expected is None or actual==expected,path
        bindings[str(path.resolve())]=actual;return raw
    captured=json.loads(bind(a.captures/'validation.json'));assert captured['passed']
    for path,digest in captured['source_bindings'].items():bind(Path(path),digest)
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    includes=['-I'+str(out),'-I'+str(ROOT/'src')]
    source=ROOT/'src/PunchOutNativeForegroundEvents.c';assembly=ROOT/'src/NativeForegroundEvents.s'
    key_source=ROOT/'src/PunchOutNativeForeground.c';library=out/'events.so'
    subprocess.run([host_compiler(),'-O2','-shared','-fPIC',*includes,str(source),str(key_source),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));ptr=C.POINTER(C.c_ubyte)
    events=lib.PO_NativeForeground_Events;events.argtypes=[C.POINTER(Source),ptr];events.restype=C.c_ubyte
    key=lib.PO_NativeForeground_Key;key.argtypes=[C.POINTER(Source),ptr,C.c_uint16];key.restype=C.c_uint16
    ob=(C.c_ubyte*256)();eb=(C.c_ubyte*20)();kb=(C.c_ubyte*249)()
    rng=random.Random(0x4696203);cases=[]
    for height in (8,16):
        for sy in range(256):
            for x in (8,9,16,232,239,240):
                oam=bytearray((248,))*256;oam[12:16]=bytes((sy,255,255,x))
                cases.append((bytes(oam),height,None))
    for trial in range(512):cases.append((rng.randbytes(256),rng.choice((8,16)),None))
    observations=weighted_events=maximum_events=interval_checks=0
    original_cases=0
    def check(oam,height,partition=False):
        nonlocal interval_checks
        ob[:]=oam;eb[:]=bytes((165,))*20
        s=Source(ob,80,height,31,30,13,176)
        assert events(C.byref(s),C.cast(C.byref(eb,1),ptr))==1
        bitmap=expected(oam,height);assert bytes(eb)==b'\xa5'+bitmap+b'\xa5'
        if partition:
            previous=None
            for y in range(80,224):
                s.y=y;n=key(C.byref(s),kb,249);assert n!=65535
                current=bytes(kb[:n])
                if not bitmap[(y-80)//8]&(1<<((y-80)&7)):assert current==previous,(height,y,'key changed without event')
                previous=current;interval_checks+=1
        return bitmap
    for oam,height,_ in cases:check(oam,height,partition=True)
    for case in captured['cases']:
        path=a.captures/case['snapshot_file'];bind(path,case['sha256']);weights=Counter(case['fields'])
        snapshots=unpack(path)
        for index,snapshot in enumerate(snapshots):
            oam=snapshot[2048:2304];height=16 if metadata(snapshot)['control']&32 else 8
            bitmap=check(oam,height,partition=True);n=sum(v.bit_count() for v in bitmap)
            weighted_events+=n*weights[index];maximum_events=max(maximum_events,n);observations+=1
            if index%17==0:cases.append((oam,height,None));original_cases+=1
    for h in (0,7,9,15,17,255):cases.append((bytes((248,))*256,h,'height'))
    for null in ('source','oam','output'):cases.append((bytes((248,))*256,8,null))
    flags=['-mmcu=atmega644','-Os','-std=c11',*includes];objects=[]
    for name,path,rename in (('reference',source,True),('events',assembly,False),('abi',ROOT/'src/NativeForegroundKeyABI.c',False)):
        obj=out/(name+'.o');extra=['-DPO_NativeForeground_Events=PO_NativeForeground_EventsReference'] if rename else []
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj)
    elf,binary=out/'events.elf',out/'events.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,-e,PO_NativeForeground_Events',
        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');mem=bytearray(65536)
    sp,op,dest=0x640,0x800,0xa00;counts=Counter();totals=[0,0];maxima=[0,0];max_stack=0
    for index,(oam,height,null) in enumerate(cases):
        wanted=None if null else expected(oam,height)
        for variant,name in enumerate(('PO_NativeForeground_Events','PO_NativeForeground_EventsReference')):
            mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[sp:sp+8]=(0 if null=='oam' else op).to_bytes(2,'little')+bytes((80,height,31,30,13,176))
            mem[op:op+256]=oam;mem[dest-1:dest+19]=bytes((165,))*20
            regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs)
            source_pointer=0 if null=='source' else sp;output_pointer=0 if null=='output' else dest
            regs.update({24:source_pointer&255,25:source_pointer>>8,22:output_pointer&255,23:output_pointer>>8})
            final={};_,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,
                registers_out=final,flash=flash,hardware_stack=True,max_steps=100000)
            assert final[24]==int(wanted is not None),(name,index)
            assert mem[dest-1:dest+19]==(b'\xa5'+wanted+b'\xa5' if wanted is not None else bytes((165,))*20)
            assert bytes(mem[op:op+256])==oam and final[1]==0 and all(final[i]==v for i,v in saved.items())
            assert mem[0x5d]|mem[0x5e]<<8==4351
            assert all(dest<=at<dest+18 or 0x1000<=at<=4351 or at in (0x5d,0x5e) for at in writes)
            stack=[at for at in writes if at>=0x1000];max_stack=max(max_stack,4352-min(stack) if stack else 0)
            if wanted is not None:totals[variant]+=clocks;maxima[variant]=max(maxima[variant],clocks)
        counts['invalid' if wanted is None else 'valid']+=1
        if index%1024==1023:print('PASS foreground events',index+1,flush=True)
    for path in (Path(__file__),source,assembly,key_source,ROOT/'src/PunchOutNativeForegroundEvents.h',
        ROOT/'src/PunchOutNativeForeground.h',ROOT/'src/PunchOutNativeRow.h',ROOT/'src/NativeForegroundKeyABI.c',
        ROOT/'tools/pose_avr_test_cpu.py',stub,library,elf,binary):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],
        differential_cases=len(cases),original_AVR_cases=original_cases,counters=dict(counts),
        original_display_snapshots=observations,constant_key_scanline_checks=interval_checks,
        original_fields=captured['fields'],weighted_key_intervals=weighted_events,
        maximum_intervals_per_original_field=maximum_events,per_scanline_key_calls=captured['fields']*144,
        assembly_clocks=totals[0],C_clocks=totals[1],assembly_maximum_clocks=maxima[0],C_maximum_clocks=maxima[1],
        maximum_component_stack_bytes=max_stack,caller_event_bytes=18,new_static_SRAM_bytes=0,
        lookup_vector_reuse_implemented=False,whole_game_preparation_deadline_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS foreground event intervals',weighted_events,'instead of',captured['fields']*144,'key calls',flush=True)


if __name__=='__main__':main()
