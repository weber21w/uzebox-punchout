#!/usr/bin/env python3
"""AVR/C checked-read ABI, boundaries, wrap arithmetic and provider-fault fuzz."""
import argparse,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True);bindings={};(a.output/'validation.json').write_text('{"passed":false}\n')
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    stub=a.output/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim=a.output/'provider.c';shim.write_text('''#include "PunchOutNativeRowStorage.h"
volatile u8 test_epoch,mode,reads,epochs,last_n;volatile u32 last_address;volatile u16 last_to;
u8 PO_NativeRowStorage_Epoch(void){++epochs;if(mode==1 || (mode==6 && epochs==2))++test_epoch;return test_epoch;}
u8 PO_NativeRowStorage_ReadPhysical(u32 a,u8 *to,u8 n){
 ++reads;last_address=a;last_n=n;last_to=(u16)to;
 u8 count=mode==2?n/2:n;
 for(u8 i=0;i<count;++i)to[i]=(u8)(a^(a>>8)^(a>>16)^i);
 if(mode==3 || mode==4)++test_epoch;
 return mode!=2 && mode!=4;
}
''')
    flags=['-mmcu=atmega644','-Os','-flto','-ffunction-sections','-fdata-sections','-I'+str(a.output),'-I'+str(ROOT/'src')];objects=[]
    for src in [ROOT/'src/NativeForegroundVectorReadChecked.s',ROOT/'src/NativeForegroundVectorReadABI.c',ROOT/'src/NativeForegroundVectorFindSupport.c',shim]:
        obj=a.output/(src.stem+'.o');extra=['-x','assembler-with-cpp'] if src.suffix=='.s' else ['-DPO_NativeForegroundVector_ReadChecked=PO_NativeForegroundVector_ReadCheckedReference'] if src.name=='NativeForegroundVectorFindSupport.c' else []
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(src),'-o',str(obj)],check=True);objects.append(obj);bind(src)
    elf=a.output/'read.elf';binary=a.output/'read.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-flto','-Wl,--gc-sections,--relax,-u,PO_NativeForegroundVector_ReadChecked,-u,PO_NativeForegroundVector_ReadCheckedReference',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=bind(binary).ljust(65536,b'\0');bind(elf)
    cases=[];rng=random.Random(0x4696601)
    for address in (0,1,65534,65535,65536,131070,131071,131072,0xffffff00,0xfffffff0,0xffffffff):
        for at in (0,1,16,65535):
            for n in (0,1,2,22,128,255):
                for mode in range(7):cases.append((address,65535,at,n,77,0,mode))
    for at in (0,1,65534,65535):
        for size in (0,1,at,65535):cases.append((0,size,at,1,77,2,0))
    for address,n in ((65281,255),(65282,255),(65514,22),(65515,22),(130817,255),(130818,255)):
        cases.append((address,65535,0,n,77,0,0))
    for _ in range(1024):cases.append((rng.randrange(131073) if rng.randrange(4) else rng.getrandbits(32),rng.randrange(65536),rng.randrange(65536),rng.randrange(256),rng.choice((76,77)),rng.randrange(4),rng.randrange(7)))
    mem=bytearray(65536);state,dest=0x640,0x900;clocks=[0,0];maximum_stack=0;results={};faults=0
    globals_={'test_epoch':1,'mode':1,'reads':1,'epochs':1,'last_n':1,'last_address':4,'last_to':2}
    for i,(address,size,offset,n,expected_epoch,error,mode) in enumerate(cases):
        initial=bytearray(22);struct.pack_into('<IH',initial,0,address,size);initial[20:22]=bytes((expected_epoch,error));observed=[]
        for variant,name in enumerate(('PO_NativeForegroundVector_ReadChecked','PO_NativeForegroundVector_ReadCheckedReference')):
            mem[state-1:state+23]=bytes((165,))+initial+bytes((165,));mem[dest-1:dest+256]=bytes((165,))*257
            for key,count in globals_.items():
                at=symbols[key]&65535;mem[at:at+count]=bytes(count)
            mem[symbols['test_epoch']&65535]=77;mem[symbols['mode']&65535]=mode
            mem[0x5d:0x5f]=(4351).to_bytes(2,'little');regs={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved=dict(regs)
            regs.update({24:state&255,25:state>>8,22:offset&255,23:offset>>8,20:dest&255,21:dest>>8,18:n});final={}
            value,c,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,max_steps=500000)
            assert final[1]==0 and all(final[r]==v for r,v in saved.items()) and int.from_bytes(mem[0x5d:0x5f],'little')==4351
            assert all(0x20<=at<0x60 or 0x100<=at<0x140 or state<=at<state+22 or dest<=at<dest+255 or 0x1000<=at<=4351 for at in writes)
            assert mem[state-1]==mem[state+22]==mem[dest-1]==mem[dest+255]==165
            logs=tuple(bytes(mem[(symbols[key]&65535):(symbols[key]&65535)+count]) for key,count in globals_.items())
            observed.append((value,bytes(mem[state:state+22]),bytes(mem[dest:dest+255]),logs))
            clocks[variant]+=c;stack=[at for at in writes if at>=0x1000];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        assert observed[0]==observed[1],(i,cases[i],observed)
        result=(observed[0][0],observed[0][1][21]);results[str(result)]=results.get(str(result),0)+1
        if mode:faults+=1
        if (i+1)%1024==0:print('PASS checked read',i+1,flush=True)
    for path in (Path(__file__),stub,ROOT/'src/PunchOutNativeForegroundIndex.h',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,differentials=len(cases),provider_fault_mode_cases=faults,
        clocks=clocks,maximum_component_stack_bytes=maximum_stack,results=results,assembly_checked_read=True,
        actual_SPI_timing_verified=False,partial_read_failure_preserved=True,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS checked reads',len(cases),clocks,flush=True)

if __name__=='__main__':main()
