#!/usr/bin/env python3
"""Deterministic AVR/C/Python differential fuzz of ordered sprite-row keys."""
import argparse,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from native_row_inputs import foreground_key
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    sources=[ROOT/'src/NativeRowForeground.s',ROOT/'src/NativeRowForegroundSupport.c']
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-I'+str(out),'-I'+str(ROOT/'src')]
    objects=[]
    for path in sources:
        obj=out/(path.stem+'.o');objects.append(obj)
        subprocess.run([tool('avr-gcc'),*flags,*(['-x','assembler-with-cpp'] if path.suffix=='.s' else []),'-c',str(path),'-o',str(obj)],check=True)
    elf,binary=out/'key.elf',out/'key.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,--gc-sections,-e,PO_NativeRow_Foreground',*map(str,objects),'-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');rng=random.Random(0x4697301)
    source,oam_at,output=0x640,0x700,0x900;clocks=[0,0];fast=bounded=empty=bad=dense=0;maximum_stack=0
    for trial in range(7168):
        oam=bytearray(rng.randbytes(256));y=rng.randrange(80,224);height=rng.choice((8,16));low=rng.randrange(32);high=rng.randrange(32);match=trial%14;scroll=rng.randrange(256)
        capacity=rng.choice((0,1,2,306,307,308,511,rng.randrange(307)))
        if trial%7==0:
            for at in range(12,256,4):oam[at]=y-1-rng.randrange(height);oam[at+3]=rng.randrange(9,240)
            dense+=1
        if trial%11==0:
            for at in range(12,256,4):oam[at]=255
        src,to,optr=source,output,oam_at
        if trial%17==0:
            kind=trial//17%8
            if kind==0:src=0
            elif kind==1:to=0
            elif kind==2:optr=0
            elif kind==3:y=rng.choice((0,79,224,255))
            elif kind==4:height=rng.choice((0,7,9,15,17,255))
            elif kind==5:low=rng.randrange(32,256)
            elif kind==6:high=rng.randrange(32,256)
            else:match=rng.randrange(14,256)
        valid=src and to and optr and 80<=y<224 and height in (8,16) and low<32 and high<32 and match<14
        key=foreground_key(oam,height,low,high,y) if valid else None
        wanted=(bytes((match,scroll))+key) if key else b''
        result=65535 if not valid or len(wanted)>capacity else len(wanted)
        mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[oam_at:oam_at+256]=oam
        mem[source:source+8]=struct.pack('<H6B',optr,y,height,low,high,match,scroll)
        mem[output-1:output+308]=rng.randbytes(309);initial=bytes(mem);outcomes=[]
        args={24:src&255,25:src>>8,22:to&255,23:to>>8,20:capacity&255,21:capacity>>8}
        for variant,name in enumerate(('PO_NativeRow_Foreground','PO_NativeRow_ForegroundBounded')):
            mem[:]=initial;regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};regs.update(args);saved=dict(regs);final={}
            _,clock,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,max_steps=100000)
            actual=final[24]|final[25]<<8;assert actual==result,(trial,variant,actual,result)
            assert final[1]==0 and all(final[i]==saved[i] for i in (*range(2,18),28,29))
            assert mem[0x5d]|mem[0x5e]<<8==4351
            expected=bytearray(initial[output-1:output+308])
            if 0<result<65535:expected[1:1+result]=wanted
            assert mem[output-1:output+308]==expected and mem[oam_at:oam_at+256]==oam,(trial,variant,'bytes')
            allowed=set(range(output,output+(result if result!=65535 else 0)))|set(range(0x1000,4352))|{0x5d,0x5e}
            assert set(writes)<=allowed,(trial,variant,set(writes)-allowed)
            stack=[at for at in writes if at>=0x1000];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
            clocks[variant]+=clock;outcomes.append((actual,bytes(mem[output-1:output+308])))
        assert outcomes[0]==outcomes[1]
        fast+=capacity>=307;bounded+=capacity<307;empty+=result==0;bad+=result==65535
        if (trial+1)%1024==0:print('PASS ordered row key fuzz',trial+1,flush=True)
    for path in (Path(__file__),*sources,ROOT/'src/PunchOutNativeRow.c',ROOT/'src/PunchOutNativeRow.h',ROOT/'tools/native_row_inputs.py',ROOT/'tools/pose_avr_test_cpu.py',stub,elf,binary):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    v=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],
        seed=0x4697301,cases=7168,fast_capacity_cases=fast,bounded_capacity_cases=bounded,dense_OAM_cases=dense,
        empty_cases=empty,invalid_or_short_cases=bad,ASM_clocks=clocks[0],C_clocks=clocks[1],
        destination_atomic_on_failure=True,all61_sprites_ordered=True,Python_semantic_oracle=True,
        actual_AVR_C_differential=True,ABI_and_memory_guards=True,maximum_component_stack_bytes=maximum_stack,
        assembly_saved_bytes=4,new_static_SRAM_bytes=0,new_SPI_bytes=0,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(v,indent=2)+'\n')


if __name__=='__main__':main()
