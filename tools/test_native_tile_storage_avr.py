#!/usr/bin/env python3
"""Execute the native decoder through real AVR SPI reads/writes and shadow.

Uses each opponent's resident prefix and executed original tile commands.
Epoch injections force a corrupt read retry and a completed-write retry. This
does not model the full video IRQ's instruction cost or a complete game frame.
"""
import argparse
import hashlib
import json
import random
import struct
import subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from test_triplet_video import Bus
from extract_chr_graphics import read_ines
from extract_presentation_backgrounds import make_memory
from extract_live_fight_graphics_states import call_dispatch_routine
from test_native_mac_tiles import POSES,FIELDS
from build_native_tile_storage import ROOT,shadow_addresses
from probe_128k_round_buffers import resource
from probe_128k_handoff_stream import table_ranges


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefixes',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--layouts',type=Path,help='Exercise complete allocated images, including every retained legacy byte and original sparse page')
    p.add_argument('--fuzz-commands',type=int,default=64);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    manifest=json.loads(bind(a.prefixes/'validation.json'));assert manifest['passed'] and manifest['shadow_identical_all_14']
    layouts=json.loads(bind(a.layouts/'validation.json')) if a.layouts else None
    if layouts:assert layouts['passed'] and layouts['known_resources_allocated']
    cartridge=bind(ROOT/'default/PUNCHOUT.UZE') if layouts else None
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    (out/'compat.h').write_text('#include <stdint.h>\n#if __GNUC__>=16\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n#endif\n')
    shim=out/'shim.c';shim.write_text('#include <uzebox.h>\nvolatile u8 po_opponent,po_error,po_epoch;\n')
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-fstack-usage',
        '-DPO_ROM_MAC_MOTION=1','-DPO_NATIVE_TILE_STORAGE=1','-DPO_SHARED_SCENE_READ=1',
        '-include',str(out/'compat.h'),'-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')]
    sources=[ROOT/'src'/name for name in ('PlayableStorage.c','PunchOutNativeFight.c','PunchOutNativeTiles.c','TrainingRow.s','CrowdBlend.s')]+[ROOT/'kernel/spiram.s',shim]
    objects=[]
    for source in sources:
        obj=out/(source.stem+'.o');extra=['-x','assembler-with-cpp'] if source.suffix=='.s' else []
        command_flags=flags if source.suffix=='.c' else [v for v in flags if v not in ('-include',str(out/'compat.h'))]
        subprocess.run([tool('avr-gcc'),*command_flags,*extra,'-c',str(source),'-o',str(obj)],check=True);objects.append(obj)
        bind(source)
    for path in (ROOT/'src/PunchOutNativeTileStorage.h',ROOT/'src/PunchOutNativeTiles.h',ROOT/'src/PlayableStorage.h',ROOT/'src/PunchOutMacPoseData.h',ROOT/'tools/pose_avr_test_cpu.py',Path(__file__),ROOT/'assets/punchout.nes'):bind(path)
    exports=('PO_TableReset','PO_NativeTiles_Consume','PO_NativeFight_MacPose','PO_NativeTiles_ShadowIndex')
    elf=out/'storage.elf'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,--relax,--gc-sections,-e,PO_TableReset',
        *['-Wl,-u,'+v for v in exports],*map(str,objects),'-lgcc','-o',str(elf)],check=True)
    binary=out/'storage.bin';subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0')
    positions=shadow_addresses();index_by_address={a:i for i,a in enumerate(positions)}
    mem=bytearray(65536);map_cases=0
    for address in range(0x4000):
        result,_,_,_,_=run(program,symbols['PO_NativeTiles_ShadowIndex'],mem,0,0,0,0,registers={24:address&255,25:address>>8})
        assert result==index_by_address.get(address,255),(hex(address),'shadow index',result)
        map_cases+=1
    rom=read_ines(ROOT/'assets/punchout.nes');rng=random.Random(0x1F1AC800)
    reports=[];cases=read_retries=write_retries=0;maximum=0;ordered_writes=0
    legacy_byte_checks=native_byte_checks=0
    for match in range(14):
        prefix=bind(a.prefixes/f'prefix-{match:02}.bin')
        assert hashlib.sha256(prefix).hexdigest()==manifest['cases'][match]['sha256']
        if layouts:
            image=bytearray(bind(a.layouts/f'fight-{match:02}.bin'))
            assert hashlib.sha256(image).hexdigest()==layouts['cases'][match]['sha256']
            assert struct.unpack_from('<I',image,31232+321)[0]==0
        else:
            image=bytearray(131072);image[:8192]=prefix
            struct.pack_into('<I',image,31232+321,0)
        before_image=bytes(image)
        mem=bytearray(65536);mem[0x22]=0xB5;mem[0x5D]=0xFF;mem[0x5E]=0x10
        def address(name):return symbols[name]&65535
        mem[address('po_opponent')]=match
        bus=Bus(image,mem);arm_read=arm_write=False
        def io_read(at,clock):
            nonlocal arm_read,read_retries
            value=bus.read(at,clock)
            if at==0x4E and arm_read:
                arm_read=False;read_retries+=1
                mem[address('po_epoch')]=(mem[address('po_epoch')]+1)&255
                return value^128
            return value
        def io_write(at,value,clock):
            nonlocal arm_write,write_retries
            previous=bus.writes;bus.write(at,value,clock)
            if bus.writes!=previous and arm_write:
                arm_write=False;write_retries+=1
                mem[address('po_epoch')]=(mem[address('po_epoch')]+1)&255
        def call(name,regs):
            bus.last=None
            return run(program,symbols[name],mem,0,0,0,0,registers=regs,
                io_read=io_read,io_write=io_write,flash=flash,max_steps=200000,hardware_stack=True)
        arm_read=True;call('PO_TableReset',{})
        if layouts:
            legacy={}
            for lo,hi,at in table_ranges(resource(cartridge,match)):
                fight=resource(cartridge,match)
                legacy.update({v:fight[at+v-lo] for v in range(lo,hi)})
            directory=struct.unpack_from('<I',image,32768+28)[0]
            for at in range(directory,directory+256,6):
                lo,hi,page=struct.unpack_from('<HHH',image,at)
                if not hi:break
                for address_ in range(lo,hi):
                    got,_,_,_,_=call('PO_TableByte',{24:address_&255,25:address_>>8})
                    assert got==legacy[address_],(match,hex(address_),'real relocated legacy read')
                    legacy_byte_checks+=1
            else:raise AssertionError('Legacy directory lacks sentinel')
            for index in range(128):
                high=0x80+index;page=struct.unpack_from('<H',prefix,index*2)[0]
                if page==65535 or 0xC8<=high<=0xD1:continue
                for low in range(256):
                    got,_,_,_,_=call('PO_TableByte',{24:low,25:high})
                    assert got==prefix[page*256+low],(match,hex(high*256+low),'real original native read')
                    native_byte_checks+=1
        original=make_memory(rom.prg);original[0x8000:0xA000]=rom.prg[11*8192:12*8192]
        initial=bind(a.prefixes/f'initial-{match:02}.ppu');original.ppu[0x2000:0x2800]=initial
        original[0x10]=0x14
        sequence=(*POSES,*(rng.choice(POSES) for _ in range(a.fuzz_commands)))
        for step,pose in enumerate(sequence):
            original[0x60]=0x80;original[0x61]=pose;original.ppu_address_high=True
            base=0x600;mem[base:base+256]=original[:256]
            call_dispatch_routine(original,0x8280)
            result,_,_,_,_=call('PO_NativeFight_MacPose',{24:base&255,25:base>>8,22:0,23:8})
            assert result==0 and all(mem[base+x]==original[x] for x in FIELDS),(match,pose,'pose')
            original.writes=[];call_dispatch_routine(original,0x8020)
            arm_read=step%17==0;arm_write=step%23==0
            result,clocks,_,_,_=call('PO_NativeTiles_Consume',{24:base&255,25:base>>8,22:0,23:8})
            assert result==0 and not mem[address('po_error')],(match,step,pose,'storage status',result,mem[address('po_error')])
            assert all(mem[base+x]==original[x] for x in FIELDS),(match,step,'RAM')
            assert image[7962:8173]==bytes(original.ppu[p] for p in positions),(match,step,pose,'persistent shadow')
            assert image[:7962]==before_image[:7962] and image[8173:]==before_image[8173:],(match,step,'write escaped shadow')
            maximum=max(maximum,clocks);ordered_writes+=len(original.writes);cases+=1
        reports.append(dict(match=match,commands=len(sequence),persistent_shadow_exact=True))
        print('PASS native SPI tiles',match,len(sequence),'commands',flush=True)
    for name,digest in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        spi_capacity=131072,real_spi_assembly=True,shared_epoch_reader=True,
        compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],
        cases=cases,shadow_mapping_cases=map_cases,original_tile_writes=ordered_writes,
        full_allocated_images_tested=layouts is not None,
        relocated_legacy_byte_checks=legacy_byte_checks,original_native_page_byte_checks=native_byte_checks,
        corrupt_reads_retried=read_retries,completed_writes_retried=write_retries,
        maximum_command_clocks_with_spi=maximum,linked_component_bytes=binary.stat().st_size,
        full_irq_cost_verified=False,whole_bout_pacing_verified=False,
        cases_by_match=reports,source_bindings=bindings,elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_bindings','cases_by_match')},indent=2))


if __name__=='__main__':main()
