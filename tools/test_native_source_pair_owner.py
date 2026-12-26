#!/usr/bin/env python3
"""AVR/C pure owner-check ABI and all byte-valued front-field cases."""
import argparse,hashlib,json,random
from pathlib import Path
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('executable','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    elf=a.executable/'prepare.elf';program,symbols=load(elf);bind(elf);binary=bind(a.executable/'prepare.bin')
    flash=bytes(32768)+binary;flash=flash.ljust(65536,b'\0');state=0x680;owner=symbols['po_native_source_front']&65535
    mem=bytearray(65536);rng=random.Random(0x4696603);cases=[]
    for front in range(256):
        for back in sorted({0,1,2,255,front^1}):
            for active in (0,1,2,255):cases.append((front,back,active,False))
    for active in (0,1,2,255):cases.append((0,1,active,True))
    clocks=[0,0];current_clocks=[0,0]
    for i,(front,back,active,null) in enumerate(cases):
        results=[]
        for v,name in enumerate(('PO_NativeSourcePair_IsCurrent','PO_NativeSourcePair_IsCurrentReference')):
            mem[state:state+42]=rng.randbytes(42);mem[state+40:state+42]=bytes((front,back));mem[owner]=active
            mem[0x5d:0x5f]=(4351).to_bytes(2,'little');regs={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved=dict(regs);final={}
            ptr=0 if null else state;regs.update({24:ptr&255,25:ptr>>8});before=bytes(mem[state:state+42])
            value,c,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,max_steps=10000)
            assert final[1]==0 and all(final[r]==x for r,x in saved.items()) and int.from_bytes(mem[0x5d:0x5f],'little')==4351
            assert mem[state:state+42]==before and mem[owner]==active
            assert all(0x20<=p<0x60 or 0x1000<=p<=4351 for p in writes)
            results.append(value);clocks[v]+=c
            if value:current_clocks[v]+=c
        assert results[0]==results[1]==int(not null and front<2 and back==(front^1) and active==front),cases[i]
    for path in (Path(__file__),ROOT/'src/PunchOutNativeSourcePair.c',ROOT/'src/PunchOutNativeSourcePair.h',ROOT/'src/NativeSourcePairIsCurrent.s',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,owner_differentials=len(cases),all_front_bytes=True,
        clocks=clocks,current_owner_clocks=current_clocks,assembly_owner_check=True,new_static_SRAM_bytes=0,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS owner check',len(cases),clocks,flush=True)

if __name__=='__main__':main()
