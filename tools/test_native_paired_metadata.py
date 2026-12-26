#!/usr/bin/env python3
"""Read every NR52 metadata byte through the real AVR reader after repacking."""
import argparse,hashlib,json,struct,subprocess
from pathlib import Path
from avr_tools import tool
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('layouts','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={};(a.output/'validation.json').write_text('{"passed":false}\n')
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    stub=a.output/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim=a.output/'reader.c';shim.write_text('''#include "PunchOutNativeRowStorage.h"
volatile u8 po_epoch;
u8 read_range(PO_NativeRowStorage *s,u16 at,u8 *to,u8 n){for(u8 i=0;i<n;++i)if(!PO_NativeRowStorage_Read(s,at+i,to+i))return 0;return 1;}
u8 state_bytes(void){return sizeof(PO_NativeRowStorage);}
''')
    compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        header=a.output/'compat.h';header.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n');compat=['-include',str(header)];bind(header)
    flags=['-mmcu=atmega644','-DPO_T3_CROWD_SLOT_BYTES=704','-Os','-flto','-ffunction-sections','-fdata-sections','-I'+str(a.output),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')];objects=[]
    sources=[ROOT/'src/PunchOutNativeRowStorage.c',ROOT/'src/PlayableNativeRows.c',ROOT/'kernel/spiram.s',shim]
    for src in sources:
        obj=a.output/(src.stem+'.o');extra=['-x','assembler-with-cpp'] if src.suffix=='.s' else compat
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(src),'-o',str(obj)],check=True);objects.append(obj);bind(src)
    elf=a.output/'metadata.elf';binary=a.output/'metadata.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-flto','-Wl,--gc-sections,--relax,-u,PO_NativeDirectMetadata_Init,-u,read_range,-u,state_bytes',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);bind(elf);flash=bind(binary).ljust(65536,b'\0');mem=bytearray(65536);mem[0x22]=0xb5
    epoch=symbols['po_epoch']&65535;state,cache,dest=0x680,0xa00,0xa40;minimum_gap=999999;max_stack=0
    def call(name,args,bus):
        nonlocal minimum_gap,max_stack
        mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
        value,c,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=args,flash=flash,hardware_stack=True,io_read=bus.read,io_write=bus.write,max_steps=500000)
        assert int.from_bytes(mem[0x5d:0x5f],'little')==4351 and bus.port&16 and bus.pending is None and not bus.stores
        assert all(0x20<=p<0x60 or state<=p<state+64 or cache<=p<cache+16 or dest<=p<dest+16 or 0x1000<=p<=4351 for p in writes)
        minimum_gap=min(minimum_gap,bus.minimum_read_gap);stack=[p for p in writes if p>=0x1000];max_stack=max(max_stack,4352-min(stack) if stack else 0)
        return value,c
    report=json.loads(bind(a.layouts/'validation.json'));assert report['passed'];cases=[];total=0
    for m in range(14):
        image=bind(a.layouts/f'fight-{m:02}.bin');layout=json.loads(bind(a.layouts/f'fight-{m:02}.json'))
        physical=b''.join(image[s['address']:s['address']+s['bytes']] for s in layout['native_row_lookup']['segments'])
        assert physical[:4]==b'NR52';logical=physical[20:];assert len(logical)==int.from_bytes(physical[8:10],'little')
        bus=CacheSPI(bytearray(image),mem);mem[epoch]=77;mem[state-1:state+65]=bytes((165,))*66;mem[cache-1:cache+17]=bytes((165,))*18
        assert call('PO_NativeDirectMetadata_Init',{24:state&255,25:state>>8,22:cache&255,23:cache>>8},bus)[0]
        clocks=0
        for at in range(0,len(logical),16):
            n=min(16,len(logical)-at);mem[dest-1:dest+17]=bytes((165,))*18
            ok,c=call('read_range',{24:state&255,25:state>>8,22:at&255,23:at>>8,20:dest&255,21:dest>>8,18:n},bus)
            assert ok and mem[dest:dest+n]==logical[at:at+n]
            assert mem[dest-1]==mem[dest+n]==mem[state-1]==mem[state+64]==mem[cache-1]==mem[cache+16]==165
            total+=n;clocks+=c
        row=dict(match=m,logical_bytes=len(logical),segments=len(layout['native_row_lookup']['segments']),clocks=clocks,all_bytes_exact=True)
        cases.append(row);print('PASS paired metadata',row,flush=True)
    for path in (Path(__file__),stub,ROOT/'src/PunchOutNativeRowStorage.h',ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    v=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,real_AVR_SPI=True,profiles=14,
        exact_logical_bytes=total,maximum_segments=max(c['segments'] for c in cases),minimum_SPI_read_gap=minimum_gap,
        maximum_component_stack_bytes=max_stack,glyph_metadata_operands_unchanged=True,cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(v,indent=2)+'\n')

if __name__=='__main__':main()
