#!/usr/bin/env python3
"""Execute the linked AVR tile decoder against original 6502 tile writes.

Read/write hooks stand in for SPI transactions; reported decoder clocks exclude
the storage backend and are not a full-frame pacing claim.
"""
import argparse
import hashlib
import json
import random
import subprocess
from pathlib import Path
from avr_tools import tool
from extract_chr_graphics import read_ines
from extract_presentation_backgrounds import make_memory
from extract_live_fight_graphics_states import call_dispatch_routine
from pose_avr_test_cpu import load,run
from test_native_mac_tiles import ROOT,POSES,FIELDS


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--streams',type=Path,required=True)
    p.add_argument('--relax',action='store_true');a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    evidence=json.loads(bind(a.streams/'validation.json'));assert evidence['passed']
    blob=bind(a.streams/'streams.bin');assert hashlib.sha256(blob).hexdigest()==evidence['stream_pool_sha256']
    first=evidence['stream_first']
    for path in (ROOT/'src/PunchOutNativeTiles.c',ROOT/'src/PunchOutNativeTiles.h',ROOT/'src/PunchOutNativeFight.c',ROOT/'src/PunchOutMacPoseData.h'):
        assert hashlib.sha256(path.read_bytes()).hexdigest()==evidence['source_bindings'][str(path)]
        bind(path)
    bind(Path(__file__));bind(ROOT/'tools/pose_avr_test_cpu.py');bind(ROOT/'assets/punchout.nes')
    (out/'uzebox.h').write_text('#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    (out/'compat.h').write_text('#include <stdint.h>\n#if __GNUC__>=16\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n#endif\n')
    hooks=out/'hooks.c';hooks.write_text('''#include "PunchOutNativeTiles.h"
u8 PO_NativeTiles_Read(u16 address){(void)address;return 0;}
void PO_NativeTiles_Write(u16 address,u8 value){(void)address;(void)value;}
''')
    elf=out/'tiles.elf'
    command=[tool('avr-gcc'),'-mmcu=atmega644','-std=c99','-Os','-ffunction-sections',
        '-fdata-sections','-fstack-usage','-nostdlib','-include',str(out/'compat.h'),'-I'+str(out),'-I'+str(ROOT/'src'),
        '-Wl,-e,PO_NativeTiles_Consume,-u,PO_NativeTiles_Read,-u,PO_NativeTiles_Write,-u,PO_NativeFight_MacPose,--gc-sections']
    if a.relax:command+=['-Wl,--relax']
    subprocess.run([*command,str(ROOT/'src/PunchOutNativeTiles.c'),str(ROOT/'src/PunchOutNativeFight.c'),str(hooks),'-o',str(elf)],check=True)
    binary=out/'tiles.bin';subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);rng=random.Random(0x80438280)
    rom=read_ines(ROOT/'assets/punchout.nes');cases=writes=0;maximum=0;reads=set()
    for increment in (0,4):
        for pose in POSES:
            original=make_memory(rom.prg);original[0x8000:0xA000]=rom.prg[11*8192:12*8192]
            original[0x10]=0x10|increment;original[0x60]=0x80;original[0x61]=pose
            mem=bytearray(65536);base=0x600;mem[base:base+2048]=original[:2048]
            mem[0x5D]=0xFF;mem[0x5E]=0x10;mem[0x5F]=0x80
            call_dispatch_routine(original,0x8280)
            result,_,_,_,_=run(program,symbols['PO_NativeFight_MacPose'],mem,0,0,0,0,
                registers={24:base&255,25:base>>8,22:0,23:8},flash=binary.read_bytes())
            assert result==0 and all(mem[base+x]==original[x] for x in FIELDS),(pose,'AVR compressed pose descriptors',result,[(hex(x),mem[base+x],original[x]) for x in FIELDS if mem[base+x]!=original[x]])
            before=bytes(mem);actual=[];restored=bytearray(rng.randbytes(16384));original.ppu[:]=restored
            call_dispatch_routine(original,0x8020)
            def read_hook(registers,memory):
                address=registers[24]|registers[25]<<8
                assert first<=address<first+len(blob),(pose,hex(address),'unpacked stream')
                reads.add(address);registers[24]=blob[address-first]
            def write_hook(registers,memory):
                address=registers[24]|registers[25]<<8;value=registers[22]
                actual.append((address,value));restored[address]=value
            regs={24:base&255,25:base>>8,22:0,23:8}
            result,clocks,_,_,_=run(program,symbols['PO_NativeTiles_Consume'],mem,0,0,0,0,
                registers=regs,call_hooks={symbols['PO_NativeTiles_Read']:read_hook,symbols['PO_NativeTiles_Write']:write_hook})
            expected=[(address,value) for _,address,value in original.writes]
            assert result==0 and actual==expected,(pose,'ordered AVR tile writes',result,actual[:12],expected[:12])
            assert restored==original.ppu,(pose,'persistent AVR PPU')
            assert all(mem[base+x]==original[x] for x in FIELDS),(pose,'RAM')
            assert all(mem[i]==before[i] for i in range(base,base+2048) if i-base not in (0x60,0x63,0x69)),(pose,'unrelated RAM')
            maximum=max(maximum,clocks);writes+=len(actual);cases+=1
    assert len(reads)==evidence['original_stream_bytes_read']
    for name,digest in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
    report=dict(passed=True,status='complete',component_only=True,runtime_integrated=False,
        compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],
        linker_relaxation=a.relax,cases=cases,legal_descriptors=len(POSES),ordered_tile_writes=writes,
        stream_bytes_read=len(reads),full_retained_ppu_checked=True,caller_abi_checked=True,
        linked_component_flash_bytes=len(binary.read_bytes()),compressed_pose_descriptors_verified=True,
        maximum_decoder_clocks_excluding_storage=maximum,
        storage_backend_verified=False,whole_bout_pacing_verified=False,
        source_bindings=bindings,elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='source_bindings'},indent=2))


if __name__=='__main__':main()
