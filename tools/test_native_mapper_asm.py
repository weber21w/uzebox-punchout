#!/usr/bin/env python3
"""Compare original mapper transfers in ASM, C and the pattern-address oracle."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess

from avr_tools import tool
from capture_native_display import unpack, metadata
from pose_avr_test_cpu import load, run
from test_native_mapper import reference

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',type=Path,default=ROOT/'build/native-roster-display-v54')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=True,parents=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or h==expected,path
        bindings[str(path.resolve())]=h;return raw
    capture=json.loads(bind(a.captures/'validation.json'));assert capture['passed'] and capture['original_ROM_executed']
    for path,h in capture['source_bindings'].items():bind(Path(path),h)
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    sources=[ROOT/'src'/n for n in ('NativeMapperSprites.s','NativeMapperSpritesReference.c')]
    compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0]
    objects=[]
    for path in sources:
        obj=out/(path.stem+'.o');objects.append(obj)
        subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections',
            '-I'+str(out),'-I'+str(ROOT/'src'),'-c',str(path),'-o',str(obj)],check=True)
    elf,binary=out/'mapper.elf',out/'mapper.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',
        '-Wl,--gc-sections,--relax,-e,PO_NativeMapper_Sprites,-u,PO_NativeMapper_SpritesReference',
        *map(str,objects),'-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');rng=random.Random(0x4697002)
    queries=[];real_oams=set()
    for case in capture['cases']:
        path=a.captures/case['snapshot_file'];bind(path,case['sha256']);snapshots=unpack(path)
        selected=sorted({0,len(snapshots)-1,*[rng.randrange(len(snapshots)) for _ in range(6)]})
        for i in selected:
            snap=snapshots[i];height=16 if metadata(snap)['control']&32 else 8;oam=snap[2048:2304];real_oams.add((height,oam))
    for height,oam in sorted(real_oams):
        for y in (1,8,16,80,88,94,95,96,136,176,216,223,239,240):queries.append((oam,y,height))
    for i in range(1024):
        oam=bytearray(rng.randbytes(256));height=8 if i&1 else 16;y=rng.randrange(1,241)
        for index in range(64):
            if rng.randrange(3)==0:oam[index*4+1]=rng.choice((252,253,254,255))
            if rng.randrange(2):oam[index*4]=rng.choice((0,239,240,248,255,max(0,y-rng.randrange(height+1))))
        queries.append((bytes(oam),y,height))
    # Explicit eight invisible helpers suppress a later trigger; seven do not
    # suppress the empty high-table FE slot. Other boundary cases span every Y.
    for y in range(1,241):
        oam=bytearray((255,0,0,0))*64
        for i in range(9):oam[i*4:i*4+4]=bytes((y-1,253 if i==8 else 0,0,255))
        for h in (8,16):queries.append((bytes(oam),y,h))
    invalid=[(0,1,8,0),(0x600,0,8,0),(0x600,241,8,0),(0x600,255,16,0),
             (0x600,1,0,0),(0x600,1,9,0),(0x600,1,8,4),(0x600,1,16,255)]
    mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');totals=[0,0];maximum=[0,0];cases=0
    def call(name,pointer,y,height,state):
        args={24:pointer&255,25:pointer>>8,22:y,20:height,18:state}
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs);regs.update(args);final={}
        _,clocks,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True)
        assert final[1]==0 and all(final[i]==v for i,v in saved.items()),name
        assert mem[0x5d]|mem[0x5e]<<8==4351
        assert all(0x20<=at<0x60 or 0x1000<=at<=4351 for at in writes)
        assert all(0x20<=at<0x60 or 0x1000<=at<=4351 or 0x600<=at<0x700 for at in reads)
        return final[24],clocks
    for oam,y,height in queries:
        mem[0x5ff:0x701]=b'\xa5'+oam+b'\xa5';expected=reference(oam,y,height)
        for state in range(4):
            for variant,name in enumerate(('PO_NativeMapper_Sprites','PO_NativeMapper_SpritesReference')):
                result,clocks=call(name,0x600,y,height,state);assert result==expected[state],(cases,y,height,state,name,result,expected)
                totals[variant]+=clocks;maximum[variant]=max(maximum[variant],clocks)
                assert mem[0x5ff:0x701]==b'\xa5'+oam+b'\xa5'
            cases+=1
    for args in invalid:
        for name in ('PO_NativeMapper_Sprites','PO_NativeMapper_SpritesReference'):assert call(name,*args)[0]==255
    for path in (Path(__file__),*sources,ROOT/'src/PunchOutNativeMapper.c',ROOT/'src/PunchOutNativeMapper.h',
                 ROOT/'tools/test_native_mapper.py',ROOT/'tools/compile_spi_fight_latch_candidates.py',
                 ROOT/'tools/capture_native_display.py',ROOT/'tools/pose_avr_test_cpu.py',stub,elf,binary):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=compiler,
        profiles=14,selected_distinct_ROM_oam=len(real_oams),seeded_OAM_cases=1024,all_Y_first_eight_cases=480,
        ASM_C_pattern_address_differentials=cases,invalid_cases=len(invalid),ASM_clocks=totals[0],C_clocks=totals[1],
        ASM_maximum_clocks=maximum[0],C_maximum_clocks=maximum[1],saved_register_bytes=0,new_static_SRAM_bytes=0,
        ABI_and_OAM_guards=True,first_eight_invisible_helpers_and_dummy_FE=True,physical_AVR_stack=True,
        SPI_cost_included=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS assembly mapper',cases,'ASM/C/pattern-address cases; clocks',totals,flush=True)


if __name__=='__main__':main()
