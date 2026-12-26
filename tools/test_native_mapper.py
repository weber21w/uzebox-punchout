#!/usr/bin/env python3
"""Check native MMC2 sprite transfers on host and physical-stack AVR.

Uses all distinct captured OAM snapshots plus seeded synthetic evaluation and
first-eight/dummy-slot cases. This does not supply the live OAM frontend or
prove a whole-field CPU budget. Mesen pixel verification is a separate gate.
"""
import argparse,ctypes as C,hashlib,json,random,subprocess
from pathlib import Path
from avr_tools import tool,host_compiler
from pose_avr_test_cpu import load,run
from compile_spi_fight_latch_candidates import mmc2_trigger_for_address

ROOT=Path(__file__).resolve().parents[1]


def reference(oam,y,height):
    states=list(range(4));count=0
    for index in range(64):
        sy,tile,attr,_=oam[index*4:index*4+4];top=int(sy)+1
        if not top<=y<top+height:continue
        row=y-top
        if attr&128:row=height-1-row
        address=(((tile&1)*4096+(tile&254)*16+(row//8)*16+row%8)
                 if height==16 else tile*16+row)
        trigger=mmc2_trigger_for_address(address+8)
        if trigger:
            states=[(s&1)|((trigger-1)<<1) if address&4096 else (s&2)|(trigger-1) for s in states]
        count+=1
        if count==8:break
    if height==16 and count<8:states=[s|2 for s in states]
    return states


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',nargs='+',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    source=ROOT/'src/PunchOutNativeMapper.c';header=ROOT/'src/PunchOutNativeMapper.h'
    libpath=out/'mapper.so'
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared','-I'+str(out),'-I'+str(ROOT/'src'),str(source),'-o',str(libpath)],check=True)
    lib=C.CDLL(str(libpath));call=lib.PO_NativeMapper_Sprites;ptr=C.POINTER(C.c_ubyte)
    call.argtypes=[ptr,C.c_ubyte,C.c_ubyte,C.c_ubyte];call.restype=C.c_ubyte
    snapshots=set();fields=0
    for folder in a.captures:
        data=json.loads(bind(folder/'contexts.json'));case_path=Path(data['source_case']);case=json.loads(bind(case_path));entry=bind(case_path.parent/case['entry_file'])
        height=entry[0x80];assert height in (8,16);fields+=len(data['fields'])
        snapshots.update((height,bytes(c['oam'])) for c in data['contexts'])
    buffer=(C.c_ubyte*256)();host_cases=0;avr_queries=[];forms=set()
    for height,oam in sorted(snapshots):
        buffer[:]=oam
        for y in range(1,241):
            expected=reference(oam,y,height)
            for state in range(4):assert call(buffer,y,height,state)==expected[state];host_cases+=1
            key=(height,tuple(expected))
            if key not in forms:forms.add(key);avr_queries.append((oam,y,height,expected))
    rng=random.Random(0x16FD41);fuzz=8192
    for i in range(fuzz):
        oam=bytearray(rng.randbytes(256));height=8 if i&1 else 16;y=rng.randrange(1,241)
        for index in range(64):
            if rng.randrange(3)==0:oam[index*4+1]=rng.choice((252,253,254,255))
            if rng.randrange(2):oam[index*4]=rng.choice((0,239,240,248,255,max(0,y-rng.randrange(height+1))))
        buffer[:]=oam;expected=reference(oam,y,height)
        for state in range(4):assert call(buffer,y,height,state)==expected[state];host_cases+=1
        if i<512:avr_queries.append((bytes(oam),y,height,expected))
    invalid=[(None,1,8,0)]+[(buffer,y,h,s) for y,h,s in ((0,8,0),(241,8,0),(255,16,0),(1,0,0),(1,9,0),(1,8,4),(1,16,255))]
    for args in invalid:assert call(*args)==255
    elf=out/'mapper.elf'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-fstack-usage',
        '-I'+str(out),'-I'+str(ROOT/'src'),'-nostdlib','-Wl,--gc-sections,--relax,-u,PO_NativeMapper_Sprites,-e,PO_NativeMapper_Sprites',
        str(source),'-lgcc','-o',str(elf)],check=True)
    binary=out/'mapper.bin';subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');mem=bytearray(65536)
    mem[0x5d]=255;mem[0x5e]=16;avr_cases=maximum=0
    for oam,y,height,expected in avr_queries:
        mem[0x600:0x700]=oam
        for state in range(4):
            result,clocks,_,writes,reads=run(program,symbols['PO_NativeMapper_Sprites'],mem,0,0,0,0,
                registers={24:0,25:6,22:y,20:height,18:state},flash=flash,hardware_stack=True)
            assert result==expected[state] and mem[0x600:0x700]==oam
            assert all(0x20<=at<0x60 or 0x1000<=at<0x1100 for at in writes)
            assert all(0x20<=at<0x60 or 0x1000<=at<0x1100 or 0x600<=at<0x700 for at in reads)
            maximum=max(maximum,clocks);avr_cases+=1
    for path in (Path(__file__),source,header,ROOT/'tools/compile_spi_fight_latch_candidates.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        captured_fields=fields,distinct_original_oam_snapshots=len(snapshots),host_transfer_cases=host_cases,
        seed=0x16FD41,seeded_oam_cases=fuzz,invalid_input_cases=len(invalid),avr_transfer_cases=avr_cases,
        first_eight_and_invisible_helpers=True,empty_16px_slot_FE_fetches=True,offscreen_line240_fetches=True,
        physical_avr_stack=True,caller_abi_and_write_guards=True,new_static_sram_bytes=0,
        maximum_transfer_clocks=maximum,spi_cost_included=False,whole_bout_pacing_verified=False,
        linked_text_bytes=binary.stat().st_size,source_bindings=bindings,elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_bindings'},indent=2))


if __name__=='__main__':main()
