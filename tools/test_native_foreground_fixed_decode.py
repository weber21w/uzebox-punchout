#!/usr/bin/env python3
"""Execute FG64 assembly/C decoder differentials, real keys and seeded fuzz."""
import argparse,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from native_foreground_predecoded import lookup
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('layouts','index','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false}\n')
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    stub=a.output/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    sources=[ROOT/'src'/n for n in ('PunchOutNativeForegroundFixedDecode.c','NativeForegroundFixedDecode.s','NativeForegroundVectorABI.c')]
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-I'+str(a.output),'-I'+str(ROOT/'src')];objects=[]
    for src in sources:
        obj=a.output/(src.stem+'.o');extra=['-x','assembler-with-cpp'] if src.suffix=='.s' else ['-DPO_NativeForegroundFixed_Decode=PO_NativeForegroundFixed_DecodeReference'] if src.name.endswith('Decode.c') else []
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(src),'-o',str(obj)],check=True);objects.append(obj);bind(src)
    elf=a.output/'decode.elf';binary=a.output/'decode.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,--gc-sections,--relax,-u,PO_NativeForegroundFixed_Decode,-u,PO_NativeForegroundFixed_DecodeReference',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=bind(binary).ljust(65536,b'\0');bind(elf)
    cases=[];rng=random.Random(0x4696501);real=0
    for m in range(14):
        image=bind(a.layouts/f'fight-{m:02}.bin');index=bind(a.index/f'index-{m:02}.bin')
        groups=json.loads(bind(ROOT/f'build/native-foreground-index-v62/groups-{m:02}.json'))
        state=struct.pack('<I7H4B',0,65535,1,24,24,int.from_bytes(index[18:20],'little'),len(groups),int.from_bytes(image[32792:32794],'little'),index[5],m,77,0)
        for g in groups:
            wire=lookup(index,bytes.fromhex(g['key']))
            for shift in (0,7):cases.append((state,bytes((rng.randrange(9,240),shift)),wire,25,None));real+=1
    for bits in range(1,17):
        rows=min(65535,1<<bits)
        for mask in (0,1,0x55,0xaa,255):
            for shift in range(8):
                zero=rng.randrange(rows);state=struct.pack('<I7H4B',0,65535,1,24,24,rows,1,zero,bits,0,77,0)
                raw=bytes((mask,))+b''.join(struct.pack('<HB',rng.randrange(rows),rng.randrange(256)) for _ in range(8))
                cases.append((state,bytes((rng.randrange(9,240),shift)),raw,25,None))
    boundary_state=struct.pack('<I7H4B',0,65535,1,24,24,65535,1,65534,16,0,77,0)
    late=bytes((255,))+b''.join(struct.pack('<HB',1 if y<7 else 65535,0) for y in range(8))
    cases.append((boundary_state,bytes((16,0)),late,25,None))
    cases.append((boundary_state,bytes((16,0)),bytes((0,))+bytes((255,))*24,25,None))
    zero=bytes((255,))+b''.join(struct.pack('<HB',65534,127) for _ in range(8))
    cases.append((boundary_state,bytes((239,7)),zero,25,None))
    negative=bytes((255,))+b''.join(struct.pack('<HB',1,128) for _ in range(8))
    cases.append((boundary_state,bytes((239,3)),negative,25,None))
    base=cases[0]
    for i in range(512):
        state,key,raw,n,null=base;raw=bytearray(raw);raw[rng.randrange(25)]^=1<<rng.randrange(8)
        cases.append((state,key,bytes(raw),n,null))
    for n in (0,1,24,26,255):cases.append((*base[:3],n,None))
    for null in ('state','key','raw','output'):cases.append((*base[:4],null))
    for error in (1,2,3):
        state=bytearray(base[0]);state[21]=error;cases.append((bytes(state),*base[1:]))
    for anchor in (0,8,240,255):cases.append((base[0],bytes((anchor,0)),base[2],25,None))
    for shift in (8,255):cases.append((base[0],bytes((16,shift)),base[2],25,None))
    for offset,value in ((12,0),(16,65535),(18,0),(18,17)):
        state=bytearray(base[0]);state[offset:offset+(2 if offset<18 else 1)]=value.to_bytes(2 if offset<18 else 1,'little');cases.append((bytes(state),*base[1:]))
    mem=bytearray(65536);sa,ka,ra,da=0x640,0x800,0x900,0xa00;max_stack=0;clocks=[0,0];maxima=[0,0]
    for i,(state,key,raw,n,null) in enumerate(cases):
        observed=[]
        for variant,name in enumerate(('PO_NativeForegroundFixed_Decode','PO_NativeForegroundFixed_DecodeReference')):
            mem[sa-1:sa+23]=bytes((165,))+state+bytes((165,));mem[ka:ka+len(key)]=key;mem[ra:ra+25]=raw;mem[da-1:da+25]=bytes((165,))*26
            mem[0x5d:0x5f]=(4351).to_bytes(2,'little');regs={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved=dict(regs)
            args={24:sa&255,25:sa>>8,22:ka&255,23:ka>>8,20:ra&255,21:ra>>8,18:n,16:da&255,17:da>>8}
            for kind,lo,hi in (('state',24,25),('key',22,23),('raw',20,21),('output',16,17)):
                if null==kind:args[lo]=args[hi]=0
            regs.update(args);saved={r:regs[r] for r in saved};final={}
            value,c,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,max_steps=500000)
            assert final[1]==0 and all(final[r]==v for r,v in saved.items()) and int.from_bytes(mem[0x5d:0x5f],'little')==4351
            assert all(0x20<=p<0x60 or sa<=p<sa+22 or da<=p<da+24 or 0x1000<=p<=4351 for p in writes)
            assert mem[sa-1]==mem[sa+22]==mem[da-1]==mem[da+24]==165
            if not value:assert mem[da:da+24]==bytes((165,))*24
            observed.append((value,bytes(mem[sa:sa+22]),bytes(mem[da:da+24])))
            stack=[p for p in writes if p>=0x1000];max_stack=max(max_stack,4352-min(stack) if stack else 0);clocks[variant]+=c;maxima[variant]=max(maxima[variant],c)
        assert observed[0]==observed[1],(i,state.hex(),key.hex(),raw.hex(),observed)
        if (i+1)%1024==0:print('PASS FG64 decoder',i+1,flush=True)
    for path in (Path(__file__),stub,ROOT/'src/PunchOutNativeForegroundFixed.h',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_foreground_predecoded.py'):bind(path)
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,decoder_differentials=len(cases),real_key_cases=real,profiles=14,
        clocks=clocks,maximum_clocks=maxima,maximum_component_stack_bytes=max_stack,assembly_decoder=True,output_atomic=True,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS fixed decode',len(cases),clocks,flush=True)

if __name__=='__main__':main()
