#!/usr/bin/env python3
"""Replay executed-ROM OAM fixtures through native AVR C and kernel SPI.

The fixture provides a full logical RAM image, a caller-owned OAM page and a
direct ROM-data window. This is not a packed-RAM/live-frontend integration.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import tool
from extract_chr_graphics import read_ines
from pose_avr_test_cpu import load, run
from test_native_packet_raster import TimedSPI

ROOT=Path(__file__).resolve().parents[1]


def packed_index(address):
    if address==0x410:return 0x62
    if address<0x100:return address
    if 0x300<=address<0x400:return address-0x200
    if 0x4d0<=address<0x600:return address-0x2d0
    return None


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fixtures',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--stride',type=int,default=1)
    p.add_argument('--uncached',action='store_true')
    p.add_argument('--lto',action='store_true')
    p.add_argument('--packed-ram',action='store_true')
    a=p.parse_args()
    assert a.stride>=1
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    original=json.loads(bind(a.fixtures/'validation.json'));assert original['passed']
    for path,digest in original['source_bindings'].items():
        assert hashlib.sha256(bind(Path(path))).hexdigest()==digest,path
    raw=bind(a.fixtures/'fixtures.bin')
    index=json.loads(bind(a.fixtures/'fixtures.json'))
    rom=read_ines(ROOT/'assets/punchout.nes')
    source=ROOT/'src/PunchOutNativeOAM.c'
    for path in (Path(__file__),source,ROOT/'src/PunchOutNativeOAM.inc',ROOT/'src/PunchOutNativeOAM.h',
                 ROOT/'src/PunchOutNativeContact.h',ROOT/'tools/pose_avr_test_cpu.py',
                 ROOT/'tools/test_native_packet_raster.py',ROOT/'kernel/spiram.s'):
        bind(path)
    if a.packed_ram:bind(ROOT/'src/PlayableStorage.h')
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim=out/'oam_spi.c'
    shim.write_text('''#include "PunchOutNativeOAM.h"
#include <spiram.h>
typedef struct{u16 base;u8 valid,bank,error,data[16];} ReadContext;
u8 fixture_read(void *context,u8 bank,u16 address){
 ReadContext *c=context;
 if(bank!=c->bank || address<0x8000){c->error=1;return 0;}
#if OAM_UNCACHED
 return SpiRamReadU8(0,address);
#else
 u16 base=address&0xfff0;
 if(!c->valid || c->base!=base){
  SpiRamReadInto(0,base,c->data,16);c->base=base;c->valid=1;
 }
 return c->data[address&15];
#endif
}
u8 context_size(void){return sizeof(ReadContext);}
''')
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections',
           '-DPO_ROM_MAC_MOTION=1','-DPO_NATIVE_OAM_PACKED='+str(int(a.packed_ram)),
           '-DOAM_UNCACHED='+str(int(a.uncached)),'-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')]
    if a.lto:flags.append('-flto')
    compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0]
    extra=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        compat=out/'compiler_compat.h'
        compat.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        extra=['-include',str(compat)];bind(compat)
    objects=[]
    for path in (source,shim,ROOT/'kernel/spiram.s'):
        obj=out/(path.stem+'.o')
        options=['-x','assembler-with-cpp'] if path.suffix=='.s' else extra
        subprocess.run([tool('avr-gcc'),*flags,*options,'-c',str(path),'-o',str(obj)],check=True)
        objects.append(obj)
    elf=out/'oam.elf';binary=out/'oam.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',*(['-flto'] if a.lto else []),
        '-Wl,--gc-sections,--relax,-e,PO_NativeOAM_Update,-u,fixture_read,-u,context_size',
        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    sections=subprocess.check_output([tool('avr-size'),'-A',str(elf)],text=True)
    sizes={line.split()[0]:int(line.split()[1]) for line in sections.splitlines() if line.startswith('.')}
    assert sizes.get('.bss',0)==sizes.get('.data',0)==0
    program,symbols=load(elf)
    flash=binary.read_bytes().ljust(65536,b'\0')
    mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
    image=bytearray(131072);image[0xa000:0x10000]=rom.prg[13*8192:]
    bus=TimedSPI(image,mem)
    rng=random.Random(0x4694901)
    max_stack=max_clocks=calls=0
    ram_bytes=816 if a.packed_ram else 2048
    def call(name,registers):
        nonlocal max_stack,max_clocks,calls
        saved={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved.update(registers)
        final={}
        result=run(program,symbols[name],mem,0,0,0,0,registers=saved,registers_out=final,
            flash=flash,hardware_stack=True,io_read=bus.read,io_write=bus.write,max_steps=1000000)
        assert final[1]==0 and (mem[0x5d]|mem[0x5e]<<8)==4351
        allowed=lambda at:0x20<=at<0x60 or 0x400<=at<0x500 or 0x500<=at<0x515 or \
            (0x600<=at<0x600+ram_bytes and (a.packed_ram or not 0x800<=at<0x900)) or 0xf00<=at<=0x10ff
        assert all(allowed(at) for at in result[3]),('Unexpected write',name,[hex(at) for at in result[3] if not allowed(at)][:8])
        stack=[at for at in result[3] if 0xf00<=at<=0x10ff]
        max_stack=max(max_stack,4352-min(stack) if stack else 0)
        max_clocks=max(max_clocks,result[1]);calls+=1
        return result[0],result[1]
    assert call('context_size',{})[0]==21
    callback=symbols['fixture_read']//2
    registers={24:0,25:6,22:0,23:8,20:0,21:4,18:0,19:5,16:callback&255,17:callback>>8}
    samples=[];represented=set();minimum_gap=999999
    chosen=[item for i,item in enumerate(index) if i%a.stride==0]
    for ordinal,item in enumerate(chosen):
        at=item['offset'];before=raw[at:at+2048];want=raw[at+2048:at+4096]
        assert len(want)==2048
        image[0x8000:0xa000]=rom.prg[(before[2]&15)*8192:((before[2]&15)+1)*8192]
        physical=bytearray(ram_bytes)
        for address,value in enumerate(before):
            slot=packed_index(address) if a.packed_ram else address
            if slot is not None:physical[slot]=value
        mem[0x600:0x600+ram_bytes]=physical;mem[0x400:0x500]=before[512:768]
        mem[0x3ff]=mem[0x515]=mem[0x5ff]=mem[0x600+ram_bytes]=165
        mem[0x500:0x515]=bytes(21);mem[0x503]=before[2]
        if not a.packed_ram:mem[0x800:0x900]=b'\xa5'*256 # Unused logical OAM copy.
        bus=TimedSPI(image,mem)
        ok,clocks=call('PO_NativeOAM_Update',registers)
        assert ok==0 and mem[0x504]==0,(item,'Status',ok,mem[0x504])
        got=bytearray(mem[0x600:0xe00]) if not a.packed_ram else bytearray(
            mem[0x600+packed_index(address)] if packed_index(address) is not None else 0 for address in range(2048))
        got[512:768]=mem[0x400:0x500]
        differences=[(hex(i),x,y) for i,(x,y) in enumerate(zip(got,want)) if x!=y and not 256<=i<512
                     and (not a.packed_ram or 512<=i<768 or (packed_index(i) is not None and i!=0x62))]
        assert not differences,(item,differences[:12])
        assert mem[0x3ff]==mem[0x515]==mem[0x5ff]==mem[0x600+ram_bytes]==165
        if not a.packed_ram:assert mem[0x800:0x900]==b'\xa5'*256
        represented.add(item['match'])
        minimum_gap=min(minimum_gap,bus.minimum_read_gap)
        samples.append(dict(**item,clocks=clocks,SPI_data_bytes=len(bus.reads)))
        if ordinal%128==0:print('PASS AVR',ordinal+1,'/',len(chosen),'match',item['match'],'clocks',clocks,flush=True)
    # Argument errors cannot mutate caller RAM/OAM/context.
    before=bytes(mem[0x400:0xe01]);malformed=0
    for replacement in ({24:0,25:0},{22:255,23:7},{20:0,21:0},{16:0,17:0}):
        bus=TimedSPI(image,mem)
        assert call('PO_NativeOAM_Update',registers|replacement)[0]==1
        assert mem[0x400:0xe01]==before
        malformed+=1
    for path in (out/'uzebox.h',shim,elf,binary):bind(path)
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        compiler=compiler,LTO=a.lto,ROM_data_cache_bytes=0 if a.uncached else 16,
        reader_context_bytes=21,caller_OAM_bytes=256,new_static_SRAM_bytes=0,
        full_logical_RAM_fixture=not a.packed_ram,packed_RAM_verified=a.packed_ram,
        physical_RAM_bytes=ram_bytes,original_0x62_alias_excluded=a.packed_ram,physical_AVR_stack=True,
        original_kernel_SPI=True,completed_transfer_SPI_model=True,IRQ_epoch_recovery_verified=False,
        all14_profiles_verified=represented==set(range(14)),fixture_calls=len(samples),malformed_arguments=malformed,
        calls=calls,maximum_clocks=max_clocks,maximum_stack_bytes=max_stack,
        minimum_SPI_read_gap=minimum_gap,linked_test_text_bytes=len(binary.read_bytes()),
        samples=samples,whole_bout_pacing_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS', {k:v for k,v in report.items() if k not in ('source_bindings','samples')},flush=True)


if __name__=='__main__':
    main()
