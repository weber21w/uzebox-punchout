#!/usr/bin/env python3
"""Fuzz old/new sprite-row coverage, clipping, guards and assembly ABI."""
import argparse,hashlib,json,random,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(exist_ok=True,parents=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(p):bindings[str(p.resolve())]=hashlib.sha256(p.read_bytes()).hexdigest()
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-I'+str(out)];objects=[]
    sources=[ROOT/'src/NativeForegroundDeltaMark.s',ROOT/'src/NativeForegroundDeltaMarkReference.c']
    for path in sources:
        obj=out/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else []
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj);bind(path)
    elf,binary=out/'mark.elf',out/'mark.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,--gc-sections,--relax,-e,PO_NativeForegroundDelta_Mark,-u,PO_NativeForegroundDelta_MarkReference,-u,PO_NativeForegroundDelta_Banks,-u,PO_NativeForegroundDelta_BanksReference,-u,PO_NativeForegroundDelta_Count,-u,PO_NativeForegroundDelta_CountReference',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');rng=random.Random(0x4696801);old,new,bits=0x500,0x700,0x900
    queries=[]
    for h in (8,16):
        for y in range(256):
            for x in (8,9,239,240):queries.append((h,y,x,1,False))
    for i in range(1500):queries.append((rng.choice((8,16,0,9,255)),rng.randrange(256),rng.randrange(256),rng.choice((0,1,2,8,61,62,255)),True))
    clocks=[0,0];accepted=changed=maxstack=0
    for trial,(height,y,x,count,fuzz) in enumerate(queries):
        memory=bytearray(65536);memory[0x5d:0x5f]=(4351).to_bytes(2,'little')
        a_old=bytearray(rng.randbytes(244));a_new=bytearray(a_old)
        if fuzz:
            for _ in range(rng.randrange(1,32)):
                at=rng.randrange(244);a_new[at]^=1<<rng.randrange(8)
        else:
            a_old[:4]=bytes((y,0,0,x));a_new[:4]=bytes(((y+17)&255,0,0,255-x))
        if trial%17==0:a_new=a_old[:]
        memory[old:old+244]=a_old;memory[new:new+244]=a_new
        memory[bits-1:bits+19]=b'\xa5'+(rng.randbytes(18) if trial%3 else bytes(18))+b'\xa5'
        argold=0 if fuzz and trial%11==0 else old;argnew=0 if fuzz and trial%13==0 else new;argbits=0 if fuzz and trial%19==0 else bits
        args={24:argold&255,25:argold>>8,22:argnew&255,23:argnew>>8,20:count,18:height,16:argbits&255,17:argbits>>8}
        valid=bool(argold and argnew and argbits and 1<=count<=61 and height in (8,16));want=bytearray(memory[bits:bits+18])
        if valid:
            for i in range(count):
                aa,bb=a_old[i*4:i*4+4],a_new[i*4:i*4+4]
                if aa==bb:continue
                for row in range(80,224):
                    if any(9<=entry[3]<240 and entry[0]+1<=row<entry[0]+1+height for entry in (aa,bb)):
                        offset=row-80;want[offset>>3]|=1<<(offset&7)
        results=[]
        for variant,name in enumerate(('PO_NativeForegroundDelta_Mark','PO_NativeForegroundDelta_MarkReference')):
            mm=bytearray(memory);regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};regs.update(args);saved=dict(regs);final={}
            _,cycles,_,writes,_=run(program,symbols[name],mm,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,max_steps=250000)
            assert final[1]==0 and all(final[i]==saved[i] for i in (*range(2,18),28,29)),(trial,name,'ABI')
            assert mm[0x5d]|mm[0x5e]<<8==4351 and all(bits<=at<bits+18 or 0x1000<=at<4352 for at in writes)
            assert mm[old:old+244]==a_old and mm[new:new+244]==a_new and mm[bits-1]==mm[bits+18]==165
            assert final[24]==int(valid) and mm[bits:bits+18]==want,(trial,name,height,y,x,count,list(mm[bits:bits+18]),list(want))
            stack=[v for v in writes if v>=0x1000];maxstack=max(maxstack,4352-min(stack) if stack else 0);clocks[variant]+=cycles;results.append((final[24],mm[bits:bits+18]))
        assert results[0]==results[1];accepted+=valid;changed+=want!=memory[bits:bits+18]
    bank_cases=4352;bank_clocks=[0,0];count_clocks=[0,0];bank_accepted=0
    for trial in range(bank_cases):
        mm0=bytearray(65536);mm0[0x5d:0x5f]=(4351).to_bytes(2,'little')
        current=bytearray(bytes((248,248,248,248))*61)
        h=(8,16)[(trial//2048)&1];changed_banks=(trial//512)&3;y=(trial//2)&255;tile=trial&1
        current[:4]=bytes((y,tile,0,100))
        if trial>=4096:
            current[:]=rng.randbytes(244);h=rng.choice((8,16,0,9));changed_banks=rng.randrange(5)
        mm0[new:new+244]=current;mm0[bits-1:bits+19]=b'\xa5'+rng.randbytes(18)+b'\xa5'
        if trial<146:
            pattern=bytearray(18)
            if trial==1:pattern[:]=b'\xff'*18
            elif trial>=2:pattern[(trial-2)//8]=1<<((trial-2)&7)
            mm0[bits:bits+18]=pattern
        input_arg=0 if trial>=4096 and trial%11==0 else new
        bits_arg=0 if trial>=4096 and trial%13==0 else bits
        valid=bool(input_arg and bits_arg and h in (8,16) and changed_banks<4);wanted=bytearray(mm0[bits:bits+18])
        if valid:
            for at in range(0,244,4):
                yy,tt,_,xx=current[at:at+4];bank=2 if h==16 and tt&1 else 1
                if not changed_banks&bank or not 9<=xx<240:continue
                for row in range(max(80,yy+1),min(224,yy+1+h)):
                    off=row-80;wanted[off>>3]|=1<<(off&7)
        for variant,name in enumerate(('PO_NativeForegroundDelta_Banks','PO_NativeForegroundDelta_BanksReference')):
            mm=bytearray(mm0);regs={i:rng.randrange(256) for i in (*range(2,18),28,29)}
            regs.update({24:input_arg&255,25:input_arg>>8,22:h,20:changed_banks,18:bits_arg&255,19:bits_arg>>8});saved=dict(regs);final={}
            _,clock,_,writes,_=run(program,symbols[name],mm,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,max_steps=250000)
            assert final[1]==0 and all(final[i]==saved[i] for i in (*range(2,18),28,29))
            assert final[24]==int(valid) and mm[bits:bits+18]==wanted,(trial,name,h,changed_banks)
            assert mm[new:new+244]==current and mm[bits-1]==mm[bits+18]==165 and mm[0x5d]|mm[0x5e]<<8==4351
            assert all(bits<=at<bits+18 or 0x1000<=at<4352 for at in writes)
            bank_clocks[variant]+=clock
            stack=[at for at in writes if at>=0x1000];maxstack=max(maxstack,4352-min(stack) if stack else 0)
        bank_accepted+=valid
        for variant,name in enumerate(('PO_NativeForegroundDelta_Count','PO_NativeForegroundDelta_CountReference')):
            mm=bytearray(mm0);mm[bits:bits+18]=wanted;regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs);regs.update({24:bits&255,25:bits>>8});final={}
            _,clock,_,writes,_=run(program,symbols[name],mm,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,max_steps=10000)
            assert final[1]==0 and all(final[i]==saved[i] for i in (*range(2,18),28,29))
            assert final[24]==sum(v.bit_count() for v in wanted) and mm[bits:bits+18]==wanted
            assert all(0x1000<=at<4352 for at in writes);count_clocks[variant]+=clock
            assert mm[0x5d]|mm[0x5e]<<8==4351
            stack=[at for at in writes if at>=0x1000];maxstack=max(maxstack,4352-min(stack) if stack else 0)
    for path in (Path(__file__),elf,binary,out/'uzebox.h',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,cases=len(queries),accepted=accepted,changed_bitmaps=changed,
        bank_cases=bank_cases,bank_accepted=bank_accepted,bank_ASM_clocks=bank_clocks[0],bank_C_clocks=bank_clocks[1],popcount_cases=bank_cases,popcount_zero_full_and_each_bit=True,popcount_ASM_clocks=count_clocks[0],popcount_C_clocks=count_clocks[1],all256_Y_values_and_both_heights=True,X_clipping_edges=True,independent_python_oracle=True,ABI_and_guards_verified=True,ASM_clocks=clocks[0],C_clocks=clocks[1],
        new_static_SRAM_bytes=0,saved_register_bytes=2,maximum_component_stack_bytes=maxstack,compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS delta bitmap ASM/C/Python',len(queries),accepted,changed,clocks,'bank/count',bank_cases,bank_clocks,count_clocks,flush=True)
if __name__=='__main__':main()
