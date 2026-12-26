#!/usr/bin/env python3
"""Verify crowd/effect state, RNG and PPU packet bytes against bank-$07 code."""
import hashlib,json,random,subprocess,tempfile
from pathlib import Path
from extract_live_fight_graphics_states import call_dispatch_routine
from avr_tools import host_compiler
from test_live_fight_graphics_bridge import write_stubs
ROOT=Path(__file__).resolve().parents[1]

def main():
    rom=(ROOT/'assets/punchout.nes').read_bytes();prg=rom[16:131088]
    base=bytearray(65536);base[0x8000:0xA000]=prg[7*8192:8*8192];base[0xA000:]=prg[13*8192:]
    vectors=bytearray();expected=[];labels=[];rng=random.Random(0x8A6F)
    addresses=(0x18,*range(0x40,0x47),*range(0x400,0x448),0x48A,0x4A0)
    def add(r,label):
        m=bytearray(base);m[:2048]=r;call_dispatch_routine(m,0x8A6F,30000)
        vectors.extend(r);expected.append(bytes(m[a] for a in addresses));labels.append(label)
        return bytearray(m[:2048])
    for mode in (1,2):
        for seed in range(256):
            r=bytearray(2048);r[0x40]=mode|128;r[0x18]=seed
            for frame in range(64):
                r[0x1E]=frame;r[0x410]=0
                if frame==35:r[0x40]=3
                r=add(r,f'linked/{mode}/{seed}/{frame}')
    for phase in range(256):
        for mode in (0,1,2,0x81,0x82):
            r=bytearray(rng.randbytes(2048));r[0x40]=mode;r[0x1E]=phase;r[0x46]=0
            r[0x42]=rng.choice((2,3,255));r[0x44:0x46]=b'\xD8\x8C'
            add(r,f'gate/{mode}/{phase}')
    for gesture in range(1,16):
        r=bytearray(2048);r[0x40]=1;r[0x46]=gesture
        r[0x5BD+gesture]=rng.randrange(16)
        add(r,f'gesture/{gesture}')
    harness=r'''
#include <stdio.h>
#include "PunchOutNativeCrowd.h"
static u8 prg[131072];
static u8 read_rom(void *ctx,u8 bank,u16 a){return prg[(unsigned long)bank*8192+a-0x8000];}
int main(int argc,char **argv){
 FILE *rom=fopen(argv[1],"rb");if(!rom)return 2;fseek(rom,16,SEEK_SET);
 if(fread(prg,1,sizeof(prg),rom)!=sizeof(prg))return 3;
 u8 r[2048];while(fread(r,1,sizeof(r),stdin)==sizeof(r)){
  if(PO_NativeCrowd_Frame(r,2048,0,read_rom))return 4;
  if(fwrite(r,1,sizeof(r),stdout)!=sizeof(r))return 5;
 }return 0;
}'''
    with tempfile.TemporaryDirectory(prefix='po-crowd-rom-') as path:
        tmp=Path(path);write_stubs(tmp/'include');(tmp/'test.c').write_text(harness)
        exe=tmp/'test';subprocess.run([host_compiler(),'-O2','-std=c99','-I'+str(tmp/'include'),'-I'+str(ROOT/'src'),
            str(tmp/'test.c'),str(ROOT/'src/PunchOutNativeCrowd.c'),'-o',str(exe)],check=True)
        got=subprocess.run([str(exe),str(ROOT/'assets/punchout.nes')],input=vectors,stdout=subprocess.PIPE,check=True).stdout
    assert len(got)==len(expected)*2048
    for i,want in enumerate(expected):
        row=got[i*2048:(i+1)*2048];actual=bytes(row[a] for a in addresses)
        assert actual==want,(labels[i],[(hex(a),w,v) for a,w,v in zip(addresses,want,actual) if w!=v])
    output=ROOT/'build/native-crowd-rom';output.mkdir(exist_ok=True)
    (output/'validation.json').write_text(json.dumps(dict(passed=True,cases=len(expected),
        rom_sha256=hashlib.sha256(rom).hexdigest(),addresses=list(addresses)),indent=2)+'\n')
    print('PASS',len(expected),'ROM crowd/effect transitions; RNG and PPU packets exact')
if __name__=='__main__':main()
