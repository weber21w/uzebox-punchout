#!/usr/bin/env python3
"""Exhaust combo-timer boundaries against instructions executed from Rev A.

The timer=2 opponent gate avoids dispatching new opponent commands, isolating
$C4ED..$C4FC while keeping the real subroutine entry and return intact.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from avr_tools import host_compiler
from mini6502 import CPU
from test_live_fight_graphics_bridge import write_stubs

ROOT = Path(__file__).resolve().parents[1]
ROM_SHA = '0435f6d9bcfeb474a592c3a950530a99c03a6f6cacff793dc88f822bb8cc6952'

def main():
    rom = (ROOT/'assets/punchout.nes').read_bytes()
    assert hashlib.sha256(rom).hexdigest() == ROM_SHA
    base = bytearray(65536)
    base[0xA000:] = rom[16+13*8192:16+16*8192]
    assert base[0xC4ED:0xC4FA] == bytes.fromhex('a64af009cad004864b864c864a')
    rows, expected = bytearray(), []
    addresses = (0x4A, 0x4B, 0x4C, 0x90, 0x92)
    for state in (1, 2, 13, 127):
        for timer in range(256):
            row = bytes((timer, 0xA5, 0x5A, state, 2))
            memory = bytearray(base)
            for addr, value in zip(addresses, row):
                memory[addr] = value
            CPU(memory).call(0xC4E7)
            rows.extend(row)
            expected.append(bytes(memory[addr] for addr in addresses))
    harness = r'''
#include <stdio.h>
#include <string.h>
#include "PunchOutFramePathVM.h"
int main(void) {
    u8 row[5],ram[2048];const u16 addresses[5]={0x4A,0x4B,0x4C,0x90,0x92};
    while(fread(row,1,5,stdin)==5) {
        memset(ram,0,sizeof(ram));PO_FramePathVM vm;PO_FramePathVM_Reset(&vm);
        for(int i=0;i<5;i++)ram[addresses[i]]=row[i];
        PO_FramePathVM_FrameC4E7(&vm,ram,sizeof(ram));
        for(int i=0;i<5;i++)row[i]=ram[addresses[i]];
        if(fwrite(row,1,5,stdout)!=5)return 2;
    }
    return ferror(stdin)?3:0;
}
'''
    with tempfile.TemporaryDirectory(prefix='po-combo-rom-') as directory:
        tmp = Path(directory);write_stubs(tmp/'include')
        (tmp/'test.c').write_text(harness)
        for name, source, extra in (
            ('source',ROOT/'src',[]),
            ('packed',ROOT/'default/training-runtime',[]),
            ('bytecode',ROOT/'src',['-DPO_SPI_FIGHT_VM=1']),
        ):
            exe = tmp/name
            subprocess.run([host_compiler(),'-std=c99','-O2',*extra,
                '-I'+str(tmp/'include'),'-I'+str(source),'-I'+str(ROOT/'src'),
                str(tmp/'test.c'),str(source/'PunchOutFramePathVM.c'),
                str(ROOT/'src/PunchOutFightBytecode.c'),'-o',str(exe)],check=True)
            got = subprocess.run([str(exe)],input=rows,stdout=subprocess.PIPE,check=True).stdout
            assert got == b''.join(expected), name
            print(f'PASS {name}: {len(expected)} ROM combo-timer boundaries')
    out=ROOT/'build/combo-expiration-rom';out.mkdir(exist_ok=True)
    (out/'validation.json').write_text(json.dumps(dict(passed=True,rom_sha256=ROM_SHA,
        cases=len(expected),implementations=['source','packed','bytecode']),indent=2)+'\n')

if __name__ == '__main__':
    main()
