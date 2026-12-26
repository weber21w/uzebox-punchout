#!/usr/bin/env python3
"""Check the native neutral prelude, including its skipped combo decrement.

Runs original $C4C5..$C550 instructions. The intervening $C890 graphics call is
left to the renderer, so A0/A1 are compared as pending graphics requests.
"""
import hashlib,json,subprocess,tempfile
from pathlib import Path
from avr_tools import host_compiler
from mini6502 import CPU
from test_live_fight_graphics_bridge import write_stubs
ROOT=Path(__file__).resolve().parents[1]

def main():
    rom=(ROOT/'assets/punchout.nes').read_bytes();base=bytearray(65536)
    base[0xA000:]=rom[16+13*8192:16+16*8192]
    vectors=bytearray();expected=[]
    addresses=(0x4A,0x4B,0x4C,0x90,0x91,0x92,0xBA,0x4FF,0xA0,0xA1,*range(0xB4,0xBA),0x80)
    for timer in range(256):
        for height in (0,1):
            for wide in (0,1):
                r=bytearray(2048);r[0x90]=1;r[0x91]=128;r[0x92]=1
                r[0x4A]=timer;r[0x4B]=5;r[0x4C]=1;r[0x4FF]=128|height;r[0x5CC]=wide;r[0x80]=8
                m=bytearray(base);m[:2048]=r;c=CPU(m);c.pc=0xC4C5
                for _ in range(300):
                    if c.pc==0xC550:break
                    if c.pc==0xC51B:
                        assert m[c.pc:c.pc+3]==bytes.fromhex('2090c8');c.pc=0xC51E
                    else:c.step()
                else:raise AssertionError('native neutral prelude did not finish')
                vectors.extend(r);expected.append(bytes(m[x] for x in addresses))
    harness=r'''
#include <stdio.h>
#include "PunchOutFramePathVM.h"
int main(void){u8 r[2048];PO_FramePathVM vm;while(fread(r,1,2048,stdin)==2048){
 PO_FramePathVM_Reset(&vm);if(PO_FramePathVM_StartNeutral(&vm,r,2048)!=PO_FRAMEPATH_RESULT_C4E7_TRIGGER)return 2;
 if(fwrite(r,1,2048,stdout)!=2048)return 3;
}return 0;}
'''
    with tempfile.TemporaryDirectory(prefix='po-neutral-rom-') as name:
        tmp=Path(name);write_stubs(tmp/'include');(tmp/'test.c').write_text(harness);exe=tmp/'test'
        subprocess.run([host_compiler(),'-std=c99','-O2','-I'+str(tmp/'include'),'-I'+str(ROOT/'src'),
            str(tmp/'test.c'),str(ROOT/'src/PunchOutFramePathVM.c'),'-o',str(exe)],check=True)
        got=subprocess.run([str(exe)],input=vectors,stdout=subprocess.PIPE,check=True).stdout
    assert len(got)==len(expected)*2048
    for i,want in enumerate(expected):
        row=got[i*2048:(i+1)*2048];assert bytes(row[x] for x in addresses)==want,i
    out=ROOT/'build/neutral-entry-rom';out.mkdir(exist_ok=True)
    (out/'validation.json').write_text(json.dumps(dict(passed=True,cases=len(expected),
        rom_sha256=hashlib.sha256(rom).hexdigest(),graphics_call_deferred=True,dispatch_call_deferred=True),indent=2)+'\n')
    print('PASS',len(expected),'native neutral-entry boundaries; combo/guard/dispatch timing exact')
if __name__=='__main__':main()
