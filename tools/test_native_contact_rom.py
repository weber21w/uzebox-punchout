"""ROM differential tests: contact dispatch plus real fixed-bank callbacks."""
import argparse
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

SIZE=0x800
ENTRIES=(0x805D,0xB3A3,0xB3EB,0xB2EB)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--project-root',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--cc',default='gcc')
    args=p.parse_args();root=args.project_root.resolve()
    sys.path.insert(0,str(root/'tools'))
    from mini6502 import CPU
    from test_live_fight_graphics_bridge import write_stubs
    rom=(root/'assets/punchout.nes').read_bytes();prg=rom[16:131088]
    class Bus(bytearray):
        def __init__(self,r,bank):
            super().__init__(65536)
            self[:SIZE]=r;self[0xA000:]=prg[13*8192:]
            self[0x8000:0xA000]=prg[bank*8192:(bank+1)*8192]
        def __setitem__(self,address,value):
            if address==0xAFFF:
                bank=value&15
                super().__setitem__(slice(0x8000,0xA000),prg[bank*8192:(bank+1)*8192])
            else:super().__setitem__(address,value)
    rng=random.Random(0x805D);inputs=bytearray();expected=bytearray();labels=[];counts=[0]*4
    coverage=set()
    def state():
        r=bytearray(rng.randbytes(SIZE))
        r[2]=rng.randrange(6);r[5]=0;r[6]=rng.randrange(1,4)
        r[0x323]=rng.randrange(10);r[0x324]=rng.randrange(10)
        r[0x329]=rng.randrange(2);r[0x4A]=rng.choice((0,1,16,32));r[0x4B]=rng.randrange(4)
        r[0x4C]=rng.choice((0,1,0x80));r[0x4D]=2
        r[0x4E:0x50]=b'\x00\x06';r[0x5C2:0x5C4]=b'\x20\x06'
        r[0x5D0:0x5D2]=b'\x40\x06';r[0x5D5:0x5D7]=b'\x40\x06'
        r[0x600:0x610]=bytes((0x80,0x80,0,1,2,3,0xFD,0xFE,0,1,2,3,0xFE,0xFE,0xFE,0xFE))
        r[0x620:0x630]=bytes((0,1,8,2,16,3,32,4,64,5,128,6,255,7,255,8))
        r[0x3C1]=rng.randrange(16);r[0x3C9]=rng.randrange(4)*8
        r[0x8F]=rng.randrange(3);r[0x3CA]=rng.randrange(3)
        r[0xBC]=rng.randrange(2);r[0x3C5]=rng.choice((0,0,1));r[0xBA]=0
        r[0x392]=rng.randrange(1,97);r[0x399]=rng.randrange(1,97)
        r[0x5AF]=rng.randrange(8);r[0x5D3]=rng.randrange(16);r[0x5C5]=rng.randrange(1,32)
        r[0x74]=rng.choice((0,1,2,3,0x80));r[0x75]=rng.randrange(1,16)
        r[0xB4]=rng.randrange(2);r[0xB5]=rng.randrange(16)
        for a in (0x76,0x77,0xB6,0xB7,0xB8,0xB9):r[a]=rng.choice((0,1,4,8,0x80,0xFF))
        r[0x58]=rng.choice((0,0x80,0x81));r[0x98]=rng.choice((0,0x80))
        r[0x3CB]=rng.choice((0,1,7,9));r[0x347]=rng.randrange(4)
        r[0x343]=rng.choice((0,1,0x80));r[0x342]=rng.randrange(4)
        return r
    def add(mode,r,label):
        m=Bus(r,7 if mode==0 else r[2]);cpu=CPU(m)
        cpu.pc=ENTRIES[mode];cpu.depth=0
        for _ in range(20000):
            if mode==0:coverage.add(cpu.pc)
            if not cpu.step():break
        else:raise AssertionError('ROM did not return: '+label)
        inputs.extend(bytes((mode,))+r);expected.extend(m[:SIZE]);expected.append(0)
        labels.append(label);counts[mode]+=1
    for mode in range(4):
        for trial in range(6000 if mode==0 else 1500):
            r=state()
            if mode==3:r[5]=rng.choice((0,1,2,3,255))
            add(mode,r,f'random/{mode}/{trial}')
    # Every byte value in arithmetic, native status and probability fields.
    for address in (0x98,0x58,0x74,0x75,0xB4,0xB5,0x76,0xB6,0x347,0x5B4,0x5AF,0x5D3):
        for value in range(256):
            r=state();r[address]=value
            add(0,r,f'byte/{address:04X}/{value}')
    for health in (0,1,2,3,4,15,96,127,128,255):
        for defense in (0,8,0x80,0xFF):
            for side in (0,1):
                r=state();r[0x98]=0x80;r[0xB4]=side;r[0x76+side]=defense
                r[0x392]=health;r[0xB5]=8;r[0x75]=0
                add(0,r,f'incoming/{health}/{defense}/{side}')
    for seed in range(256):
        for threshold in range(16):
            r=state();r[0x18]=seed;r[0x5B4]=threshold
            r[0x98]=0;r[0x58]=0x80;r[0x74]=0;r[0x75]=8;r[0xB6]=0;r[0xB5]=0
            r[0x76]=r[0x77]=0;r[0xBA]=r[0x4A]=0;r[0x399]=96
            r[0x347]=2;r[0x343]=0;r[0x342]=1
            add(0,r,f'star-random/{seed}/{threshold}')
    # Real ROM bank reads for refill and combo length tables (no RAM-only stub).
    for bank in range(6):
        for trial in range(256):
            r=state();r[2]=bank
            pointer=0x8000+rng.randrange(0x1E00)
            r[0x5D5:0x5D7]=pointer.to_bytes(2,'little');r[5]=1
            add(3,r,f'rom-refill/{bank}/{trial}')
            r[0x5C2:0x5C4]=pointer.to_bytes(2,'little')
            add(1,r,f'rom-combo-length/{bank}/{trial}')
    # Jump marker, alternating hands, wildcard start, offset wrap and terminator.
    for marker in (0x80,0xFC,0xFD,0xFE,0xFF):
        for punch in (0,1,2,3,0x80,0x81):
            r=state();r[0x602]=marker;r[0x603]=4;r[0x604]=punch;r[0x74]=punch
            add(2,r,f'combo-marker/{marker}/{punch}')
    for offset in (0,254,255):
        r=state();r[0x4D]=offset;r[0x600+offset]=r[0x74]=0
        add(2,r,f'combo-wrap/{offset}')
    for branch in ('incoming-trade-zero-health','combo-last-link','forced-knockdown','single-combo'):
        r=state();r[0x98]=0;r[0x58]=0x80;r[0x74]=0;r[0x75]=8
        r[0xB6]=r[0xB5]=r[0x76]=r[0x77]=r[0xBA]=r[0x4A]=0
        r[0x399]=96;r[0x3CB]=0
        if branch=='incoming-trade-zero-health':r[0x98]=0x80;r[0xB5]=8;r[0x399]=0
        if branch=='combo-last-link':r[0x58]=0x81;r[0x4A]=32;r[0x4B]=2;r[0x4C]=1;r[0x5C4]=1
        if branch=='forced-knockdown':r[0xBA]=1
        if branch=='single-combo':r[0x4A]=1;r[0x4B]=0;r[0x620:0x624]=bytes((255,1,255,1))
        add(0,r,branch)
    for address in (0x8F,0x3CA,0x3C1,0x3C9,0x50,0x18,0xBA,0x391):
        for value in range(256):
            r=state();r[5]=rng.choice((1,2));r[address]=value
            add(3,r,f'referee-byte/{address:04X}/{value}')
    # Pointer-index page crossing and all command-marker byte values.
    for marker in range(128,256):
        r=state();r[0x602]=marker;r[0x603]=4;r[0x604]=r[0x74]&0x83
        add(2,r,f'combo-all-markers/{marker}')
    harness=r'''#include <stdio.h>
#include "PunchOutNativeContact.h"
static unsigned char prg[131072];
static u8 read_rom(void *ctx,u8 bank,u16 address) {
 (void)ctx;
 if(address>=0xA000) return prg[13*8192+address-0xA000];
 if(address>=0x8000) return prg[(bank&15)*8192+address-0x8000];
 return 0;
}
int main(int argc,char **argv) {
 unsigned char row[2049],result;
 if(argc!=4) return 2;
 FILE *rom=fopen(argv[3],"rb"),*in=fopen(argv[1],"rb"),*out=fopen(argv[2],"wb");
 if(!in||!out||!rom) return 3;
 fseek(rom,16,SEEK_SET);if(fread(prg,1,sizeof(prg),rom)!=sizeof(prg)) return 4;
 while(fread(row,1,sizeof(row),in)==sizeof(row)) {
  unsigned char *r=row+1;
  switch(row[0]) {
   case 0: result=PO_NativeContact_Frame(r,2048,0,read_rom);break;
   case 1: result=PO_NativeContact_ComboStart(r,2048,0,read_rom);break;
   case 2: result=PO_NativeContact_ComboNext(r,2048,0,read_rom);break;
   default:result=PO_NativeContact_Referee(r,2048,0,read_rom);break;
  }
  if(fwrite(r,1,2048,out)!=2048 || fwrite(&result,1,1,out)!=1) return 5;
 }
 /* Invalid API inputs must return without modifying RAM. */
 for(unsigned i=0;i<sizeof(row);++i) row[i]=0xA5;
 if(PO_NativeContact_Frame(row,2047,0,read_rom)!=PO_CONTACT_BAD_MEMORY) return 6;
 if(PO_NativeContact_Frame(row,2048,0,0)!=PO_CONTACT_BAD_MEMORY) return 7;
 for(unsigned i=0;i<sizeof(row);++i) if(row[i]!=0xA5) return 9;
 /* Malformed jump loop is bounded, unlike valid original game streams. */
 for(unsigned i=0;i<sizeof(row);++i) row[i]=0;
 row[0x4E]=0;row[0x4F]=6;row[0x4D]=2;row[0x602]=255;row[0x603]=2;
 if(PO_NativeContact_ComboNext(row,2048,0,read_rom)!=PO_CONTACT_LIMIT) return 8;
 return fclose(out)!=0;
}
'''
    with tempfile.TemporaryDirectory(prefix='po-contact-') as name:
        tmp=Path(name);write_stubs(tmp/'include');(tmp/'test.c').write_text(harness)
        (tmp/'in.bin').write_bytes(inputs);exe=tmp/'test.exe'
        subprocess.run([args.cc,'-std=gnu99','-O2','-Wall','-Wextra','-Werror',
            '-I'+str(tmp/'include'),'-I'+str(root/'src'),
            str(root/'src/PunchOutNativeContact.c'),str(root/'src/PunchOutNativeRewards.c'),
            str(tmp/'test.c'),'-o',str(exe)],check=True)
        subprocess.run([str(exe),str(tmp/'in.bin'),str(tmp/'out.bin'),str(root/'assets/punchout.nes')],check=True)
        actual=(tmp/'out.bin').read_bytes()
    assert len(actual)==len(expected)
    for i,label in enumerate(labels):
        offset=i*(SIZE+1)
        for address in (*range(256),*range(512,SIZE+1)):
            if actual[offset+address]!=expected[offset+address]:
                raise AssertionError(f'{label}: ${address:04X} C={actual[offset+address]:02X} ROM={expected[offset+address]:02X}')
    report=dict(passed=True,cases=len(labels),entry_points={f'{pc:04X}':n for pc,n in zip(ENTRIES,counts)},
        dispatcher_instruction_addresses=len([pc for pc in coverage if 0x805D<=pc<0x83EB]),
        scope='All native RAM except CPU stack, actual bank switching and fixed-bank callbacks; functional parity, not video timing or complete bout integration.')
    import re
    assembly=(root/'disassembly/source_files/PRG_Bank007.asm').read_text()
    instructions={int(x,16) for x in re.findall(r'^L([0-9A-F]{4}):',assembly,re.M) if 0x805D<=int(x,16)<0x83EB}
    assert instructions<=coverage, f'Uncovered contact instructions: {sorted(instructions-coverage)}'
    report['dispatcher_instruction_coverage']=f'{len(instructions)}/{len(instructions)}'
    out=root/'default/native-contact';out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    (out/'coverage.json').write_text(json.dumps(sorted(coverage))+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
