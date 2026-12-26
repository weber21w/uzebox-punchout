#!/usr/bin/env python3
"""Differentially fuzz the bounded160-cell flat source assembly index."""
import argparse,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(exist_ok=True,parents=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path):bindings[str(path.resolve())]=hashlib.sha256(path.read_bytes()).hexdigest()
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;typedef uint32_t u32;\n')
    (out/'fixture.c').write_text('#include <uzebox.h>\nvolatile u8 po_epoch,po_native_prepare_open;\n')
    compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        (out/'compat.h').write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n');compat=['-include',str(out/'compat.h')];bind(out/'compat.h')
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-I'+str(out),'-I'+str(ROOT/'src')]
    sources=[ROOT/'src/NativeSourceFlatProbe.s',ROOT/'src/NativeSourceFlatProbeReference.c',out/'fixture.c'];objects=[]
    for path in sources:
        obj=out/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else compat
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj);bind(path)
    elf,binary=out/'probe.elf',out/'probe.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,--gc-sections,--relax,-e,PO_NativeSourceCache_ProbeAsm,-u,PO_NativeSourceCache_FlatProbeReference',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,syms=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');rng=random.Random(0x4696701)
    state,records,work,output=0x300,0x340,0x600,0x800;cases=6500;hits=misses=errors=faults=0;cycles=[0,0];maxstack=0
    def bucket(i):
        h=(((i&255)^(i>>8))*73)&255;return h-160 if h>=160 else h
    colliders=[i for i in range(30000) if bucket(i)==80][:144]
    for trial in range(cases):
        mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
        mem[syms['po_epoch']&65535]=77;mem[syms['po_native_prepare_open']&65535]=1
        mem[records:records+16]=struct.pack('<IHHHHBBBB',0,0,0,0,30000,0,0,77,0)
        pixels=rng.choice((0,53596,117854,65520,0xfffffff0))
        mem[state:state+20]=struct.pack('<HHIIIBBBB',records,work,pixels,0,0,77,0,1 if trial&1 else 5,0)
        mem[work:work+448]=b'\xff'*448
        ids=colliders if trial%7==0 else rng.sample(range(30000),rng.randrange(145))
        slots=rng.sample(range(144),len(ids))
        for rid,slot in zip(ids,slots):
            mem[work+slot*2:work+slot*2+2]=(rid|(32768 if trial%3==0 else 0)).to_bytes(2,'little')
            pos=bucket(rid)
            while mem[work+288+pos]!=255:pos=(pos+1)%160
            mem[work+288+pos]=slot
        query=rng.choice(ids) if ids and trial%3 else rng.randrange(30000)
        if trial%17==0:query=rng.choice((30000,32768,65535,131072,0xffffffff))
        if trial%19==0:mem[state+18]=rng.choice((0,2,3,4,255))
        if trial%23==0:mem[state+17]=rng.randrange(1,7)
        if trial%29==0:mem[syms['po_native_prepare_open']&65535]=0
        if trial%31==0:mem[state+16]=78
        if trial%37==0:mem[work+288:work+448]=bytes((254,))*160
        if trial%41==0:mem[work+288+bucket(query&32767)]=rng.randrange(144,254)
        if trial%43==0:
            # Occupied positions and tombstones with no terminating EMPTY.
            for pos in range(160):
                if mem[work+288+pos]==255:mem[work+288+pos]=254
        mem[output-1:output+5]=b'\xa5'*6
        argstate=0 if trial%47==0 else state;argout=0 if trial%11==0 else output
        initial=bytes(mem);outcomes=[];inject=trial%13==0
        args={24:argstate&255,25:argstate>>8,20:query&255,21:query>>8&255,22:query>>16&255,23:query>>24,18:argout&255,19:argout>>8}
        for variant,name in enumerate(('PO_NativeSourceCache_ProbeAsm','PO_NativeSourceCache_FlatProbeReference')):
            mm=bytearray(initial);regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs);regs.update(args);final={};seen=[False]
            def instruction(pc,clock,*unused):
                if inject and not seen[0] and mm[work:work+288]!=initial[work:work+288]:
                    seen[0]=True;mm[syms['po_epoch']&65535]=78
            _,clock,_,writes,_=run(program,syms[name],mm,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,instruction_hook=instruction,max_steps=100000)
            assert final[1]==0 and all(final[i]==v for i,v in saved.items() if i not in args),(trial,name,'ABI')
            assert mm[0x5d]|mm[0x5e]<<8==4351
            allowed=set(range(state,state+20))|set(range(work,work+448))|set(range(output,output+4))|set(range(0x1000,4352))
            assert set(writes)<=allowed,(trial,name,'writes',set(writes)-allowed)
            stack=[v for v in writes if v>=0x1000];maxstack=max(maxstack,4352-min(stack) if stack else 0)
            outcomes.append((final[24],mm[state:state+20],mm[work:work+448],mm[output-1:output+5],seen[0]));cycles[variant]+=clock
        assert outcomes[0]==outcomes[1],(trial,query,[(i,a,b) for i,(a,b) in enumerate(zip(outcomes[0],outcomes[1])) if a!=b])
        result=outcomes[0][0];hits+=result==2;misses+=result==1;errors+=result==0;faults+=outcomes[0][-1]
    for path in (Path(__file__),elf,binary,out/'uzebox.h',ROOT/'src/PunchOutNativeSourceCache.h',ROOT/'src/PunchOutNativeDirectRecords.h',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    result=dict(passed=True,component_only=True,ship_eligible=False,runtime_integrated=False,cases=cases,hits=hits,misses=misses,errors=errors,post_pin_epoch_faults=faults,
        colliding_IDs=len(colliders),all160_tombstones_tested=True,lookup_bounded_160=True,ABI_and_guards_verified=True,work_bytes=448,additional_static_bytes=0,
        maximum_component_stack_bytes=maxstack,ASM_clocks=cycles[0],C_clocks=cycles[1],compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS flat probe',cases,hits,misses,errors,'faults',faults,cycles,flush=True)
if __name__=='__main__':main()
