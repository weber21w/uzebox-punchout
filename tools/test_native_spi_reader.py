#!/usr/bin/env python3
"""Execute the sparse native reader and packed queue alias on linked AVR.

Uses real SPI assembly and ROM bytes in a synthetic two-bank fixture. Layout
and epoch/cache behavior are checked here; final campaign allocation is separate.
"""
import argparse,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from test_triplet_video import Bus
from extract_opponent_headers import MATCHES
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/native-spi-reader-avr'

def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUT)
    parser.add_argument('--shared-reader',action='store_true')
    args=parser.parse_args();OUT=args.output.resolve()
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    (OUT/'shim.c').write_text('''#include "PlayableStorage.h"
volatile u8 po_opponent,po_error,po_epoch;
u8 packed_read(u8 *r,u16 a){return PO_PackedRead(r,a);}
void packed_write(u8 *r,u16 a,u8 v){PO_PackedWrite(r,a,v);}
''')
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-DPO_ROM_MAC_MOTION=1',
        '-I'+str(OUT),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')]
    if args.shared_reader:flags.append('-DPO_SHARED_SCENE_READ=1')
    objects=[]
    sources=[ROOT/'src/PlayableStorage.c',OUT/'shim.c',ROOT/'kernel/spiram.s']
    if args.shared_reader:sources.extend((ROOT/'src/TrainingRow.s',ROOT/'src/CrowdBlend.s'))
    for source in sources:
        obj=OUT/(source.stem+'.o');extra=['-x','assembler-with-cpp'] if source.suffix=='.s' else []
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(source),'-o',str(obj)],check=True);objects.append(obj)
    exports=('PO_TableReset','PO_TableByte','PO_TableWord','PO_MacMotionRead','packed_read','packed_write')
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,-e,PO_TableReset,--gc-sections',
        *['-Wl,--undefined='+v for v in exports],*map(str,objects),'-lgcc','-o',str(OUT/'reader.elf')],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary','-R','.eeprom',str(OUT/'reader.elf'),str(OUT/'reader.bin')],check=True)
    flash=(OUT/'reader.bin').read_bytes().ljust(65536,b'\0')
    program,symbols=load(OUT/'reader.elf');rng=random.Random(0x469410)
    prg=(ROOT/'assets/punchout.nes').read_bytes()[16:131088];cases=injections=0
    highs=(0x80,0x9f,0xaa,0xac,0xbf,0xc0,0xc7,0xe0,0xf3,0xff)
    for match,(_,bank,_) in enumerate(MATCHES[:14]):
        mem=bytearray(65536);image=bytearray(131072);mem[0x22]=0xb5
        def addr(n):return symbols[n]&65535
        mem[addr('po_opponent')]=match;map_at=0x10000
        struct.pack_into('<I',image,31232+321,map_at);image[map_at:map_at+256]=bytes([255])*256
        for number,high in enumerate(highs):
            page=320+number;struct.pack_into('<H',image,map_at+(high-0x80)*2,page)
            if high<0xa0:source=bank*8192+(high-0x80)*256
            elif high<0xc0:source=7*8192+(high-0xa0)*256
            elif high<0xe0:source=11*8192+0x1800+(high-0xc0)*256
            else:source=13*8192+(high-0xe0)*256
            image[page*256:(page+1)*256]=prg[source:source+256]
        legacy=0x11000;struct.pack_into('<I',image,32768+28,legacy)
        struct.pack_into('<HHH',image,legacy,0x200,0x300,380*32)
        image[380*256:381*256]=rng.randbytes(256)
        bus=Bus(image,mem);armed=False;reads=0
        def io_read(at,cycle):
            nonlocal armed,reads,injections
            value=bus.read(at,cycle)
            if at==0x4e:
                reads+=1
                if armed:
                    armed=False;injections+=1;mem[addr('po_epoch')]=(mem[addr('po_epoch')]+1)&255
                    return value^128
            return value
        def call(name,regs=None,inject=False):
            nonlocal armed
            armed=inject;bus.last=None;result={}
            run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=result,
                io_read=io_read,io_write=bus.write,max_steps=200000,flash=flash)
            return result[24]|(result[25]<<8)
        call('PO_TableReset',inject=True)
        for trial in range(320):
            high=rng.choice(highs);low=rng.randrange(256);virtual=high*256+low
            if high<0xa0:source_bank=bank;original=virtual
            elif high<0xc0:source_bank=7;original=virtual-0x2000
            elif high<0xe0:source_bank=11;original=virtual-0x2800
            else:source_bank=bank;original=virtual-0x4000
            expected=prg[(13*8192+original-0xa000) if original>=0xa000 else source_bank*8192+original-0x8000]
            actual=call('PO_MacMotionRead',{22:source_bank,20:original&255,21:original>>8},trial%17==0)&255
            assert actual==expected,(match,hex(virtual),expected,actual)
            assert not mem[addr('po_error')]
            cases+=1
        for offset in (0,15,16,127,254):
            value=call('PO_TableWord',{24:offset,25:2})
            assert value==int.from_bytes(image[380*256+offset:380*256+offset+2],'little');cases+=1
        call('PO_MacMotionRead',{22:11,20:3,21:0x98});before=reads
        call('PO_MacMotionRead',{22:11,20:3,21:0x98});assert reads==before,'Cache repeated SPI reads'
        call('PO_MacMotionRead',{22:bank,20:0,21:0x90});assert mem[addr('po_error')]==31
        # Exact native $410 alias plus every retained/discarded address.
        base=0x900;mem[base:base+816]=rng.randbytes(816)
        for a in (*range(0x800),):
            i=0x62 if a==0x410 else a if a<0x100 else a-0x200 if 0x300<=a<0x400 else a-0x2d0 if 0x4d0<=a<0x600 else None
            expected=mem[base+i] if i is not None else 0
            got=call('packed_read',{24:base&255,25:base>>8,22:a&255,23:a>>8})&255
            assert got==expected,(hex(a),'packed read');cases+=1
        for a in (0x62,0x410,0x3c1,0x5ff,0x4cf,0x7ff):
            old=bytes(mem[base:base+816]);value=rng.randrange(256)
            call('packed_write',{24:base&255,25:base>>8,22:a&255,23:a>>8,20:value})
            i=0x62 if a in (0x62,0x410) else a-0x200 if a==0x3c1 else a-0x2d0 if a==0x5ff else None
            expected=bytearray(old)
            if i is not None:expected[i]=value
            assert mem[base:base+816]==expected;cases+=1
    report=dict(passed=True,component_only=True,campaign_layout_verified=False,
        shared_epoch_reader=args.shared_reader,flash=(OUT/'reader.bin').stat().st_size,
        cases=cases,matches=14,epoch_corruptions_retried=injections,
        spi_capacity=131072,native_map_pages=128,packed_bytes=816)
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
