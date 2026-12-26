#!/usr/bin/env python3
"""Fuzz exact snapshot comparisons including every input byte and split."""
import argparse,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(exist_ok=True,parents=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(p):bindings[str(p.resolve())]=hashlib.sha256(p.read_bytes()).hexdigest()
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;typedef uint32_t u32;\n')
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-I'+str(out),'-I'+str(ROOT/'src')];objects=[]
    sources=[ROOT/'src/NativeForegroundCacheCheck.s',ROOT/'src/NativeForegroundCacheCheckReference.c']
    for p in sources:
        obj=out/(p.stem+'.o');extra=['-x','assembler-with-cpp'] if p.suffix=='.s' else []
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(p),'-o',str(obj)],check=True);objects.append(obj);bind(p)
    elf,binary=out/'check.elf',out/'check.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,--gc-sections,--relax,-e,PO_NativeForegroundCache_Check,-u,PO_NativeForegroundCache_CheckReference',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,syms=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');rng=random.Random(0x4696702);source,oam,data=0x300,0x500,0x700
    queries=[]
    for offset in range(249):
        for count in (1,min(32,249-offset),249-offset):queries.append((offset,count,None,False))
        for bit in range(8):queries.append((offset,1,bit,False))
    for offset in range(200,249):
        for n in range(1,min(49,249-offset)+1):queries.append((offset,n,None,False))
    for _ in range(1200):queries.append((rng.choice((rng.randrange(256),256,65535)),rng.randrange(256),rng.choice((None,0,7)),True))
    cycles=[0,0];maxstack=accepted=0
    for trial,(offset,count,bit,invalid) in enumerate(queries):
        m=bytearray(65536);m[0x5d:0x5f]=(4351).to_bytes(2,'little');m[oam:oam+256]=rng.randbytes(256)
        m[source:source+8]=struct.pack('<HBBBBBB',oam,80,*rng.randbytes(5));snapshot=m[oam+12:oam+256]+m[source+3:source+8]
        m[data:data+256]=rng.randbytes(256)
        if offset<249:m[data:data+min(count,249-offset)]=snapshot[offset:offset+count]
        if bit is not None and count and offset<249:m[data+rng.randrange(min(count,249-offset))]^=1<<bit
        srcarg=0 if invalid and trial%7==0 else source;dataarg=0 if invalid and trial%11==0 else data
        if invalid and trial%13==0:m[source:source+2]=bytes(2)
        expected=int(bool(srcarg and dataarg and int.from_bytes(m[source:source+2],'little') and count and offset<249 and count<=249-offset and m[data:data+count]==snapshot[offset:offset+count]))
        outcomes=[];args={24:srcarg&255,25:srcarg>>8,22:offset&255,23:offset>>8,20:dataarg&255,21:dataarg>>8,18:count}
        for variant,name in enumerate(('PO_NativeForegroundCache_Check','PO_NativeForegroundCache_CheckReference')):
            mm=bytearray(m);regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs);regs.update(args);final={}
            _,clock,_,writes,_=run(program,syms[name],mm,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,max_steps=30000)
            assert final[1]==0 and all(final[i]==v for i,v in saved.items() if i not in args),(trial,'ABI')
            assert mm[0x5d]|mm[0x5e]<<8==4351 and all(0x1000<=v<4352 for v in writes)
            assert mm[source:source+8]==m[source:source+8] and mm[oam:oam+256]==m[oam:oam+256] and mm[data:data+256]==m[data:data+256]
            stack=[v for v in writes if v>=0x1000];maxstack=max(maxstack,4352-min(stack) if stack else 0);cycles[variant]+=clock;outcomes.append(final[24])
        assert outcomes==[expected,expected],(trial,offset,count,bit,outcomes,expected)
        accepted+=expected
    for p in (Path(__file__),elf,binary,out/'uzebox.h',ROOT/'src/PunchOutNativeRow.h',ROOT/'tools/pose_avr_test_cpu.py'):bind(p)
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,cases=len(queries),accepted=accepted,
        every_snapshot_byte_and_bit_tested=True,all_configuration_seams_tested=True,input_and_ABI_guards_verified=True,new_static_SRAM_bytes=0,
        ASM_clocks=cycles[0],C_clocks=cycles[1],maximum_component_stack_bytes=maxstack,
        compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS snapshot ASM/C',len(queries),accepted,cycles,flush=True)
if __name__=='__main__':main()
