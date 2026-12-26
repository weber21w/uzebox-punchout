#!/usr/bin/env python3
"""Verify legacy/default and PN44 crowd-slot address arithmetic on AVR."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false}\n');bindings={};cases=[];blobs={}
    for mode in ('legacy','default','compact'):
        source=out/f'{mode}.c'
        if mode=='legacy':
            code='''#include <stdint.h>
uint16_t cache_slot(uint8_t i){return 33280U+(uint16_t)i*1024;}
uint8_t cache_index(uint16_t at){return (at-33280U)>>10;}
'''
        else:
            code='''#include "TripletCrowdCache.h"
uint16_t cache_slot(uint8_t i){return PO_TripletCrowdSlot(i);}
uint8_t cache_index(uint16_t at){return PO_TripletCrowdSlotIndex(at);}
'''
        source.write_text(code);elf=out/f'{mode}.elf';binary=out/f'{mode}.bin'
        flags=['-DPO_T3_CROWD_SLOT_BYTES=704'] if mode=='compact' else []
        subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-nostdlib',
            '-I'+str(ROOT/'src'),*flags,'-Wl,--gc-sections,--relax,-u,cache_slot,-u,cache_index,-e,cache_slot',str(source),'-lc','-lgcc','-o',str(elf)],check=True)
        subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
        program,symbols=load(elf);blobs[mode]=binary.read_bytes();flash=blobs[mode].ljust(65536,b'\0')
        memory=bytearray(65536);memory[0x5d]=255;memory[0x5e]=16;maximum=0;queries=0
        stride=704 if mode=='compact' else 1024
        for i in range(8):
            final={};value,clocks,_,writes,reads=run(program,symbols['cache_slot'],memory,0,0,0,0,
                registers={24:i},registers_out=final,flash=flash,hardware_stack=True)
            assert final[24]|final[25]<<8==33280+i*stride
            maximum=max(maximum,clocks);queries+=1
            for at in (33280+i*stride,33280+(i+1)*stride-1):
                value,clocks,_,writes,reads=run(program,symbols['cache_index'],memory,0,0,0,0,
                    registers={24:at&255,25:at>>8},flash=flash,hardware_stack=True)
                assert value&255==i
                assert all(0x20<=p<0x60 or 0x1000<=p<0x1100 for p in writes)
                assert memory[0x5d]|memory[0x5e]<<8==0x10ff
                maximum=max(maximum,clocks);queries+=1
        cases.append(dict(mode=mode,stride=stride,AVR_queries=queries,maximum_call_clocks=maximum,text_bytes=len(blobs[mode])))
        for path in (source,elf):bindings[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
    assert blobs['legacy']==blobs['default'],'Default must retain exact legacy instructions'
    for path in (Path(__file__),ROOT/'src/TripletCrowdCache.h',ROOT/'src/TripletCrowd.inc',ROOT/'src/TripletCrowdSlots.inc',ROOT/'src/TripletAssets.h',ROOT/'tools/pose_avr_test_cpu.py'):
        bindings[str(path.resolve())]=hashlib.sha256(path.read_bytes()).hexdigest()
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        legacy_default_binary_identical=True,compact_slot_roundtrips=True,cache_entries=8,
        whole_bout_pacing_verified=False,full_native_frontend_verified=False,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='source_bindings'},indent=2))


if __name__=='__main__':main()
