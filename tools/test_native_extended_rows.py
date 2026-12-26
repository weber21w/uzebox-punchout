#!/usr/bin/env python3
"""Verify extended allocated NR52 operands, guarded composition and AVR SPI.

The calibration drawing overlay is deliberately separate from the metadata
test ELF. Neither ELF is represented as a complete playable frontend.
"""
import argparse
from collections import Counter
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import host_compiler,tool
from pose_avr_test_cpu import load,run
from test_native_direct_metadata import queries
from test_native_mac_composite_rows import REGS
from test_native_packet_raster import TimedSPI

ROOT=Path(__file__).resolve().parents[1]


def packed(row):
    assert row['spi'] is None and len(row['draws'])==1 and not row['ko']
    pc,x=row['draws'][0]
    return struct.pack('<IIHH4B',0,0,pc,0,x,0,0,2)


def safe(gid,fine,origin,fg,width):
    if fg:
        left=(origin*8&255)+176-fg[1]
        for at in range(2,len(fg),5):
            bank,tile,phase,attr,x=fg[at:at+5]
            if not attr&32 and x-16<left+width and x-8>left:return False
    return True


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('layouts','previous','occlusion','templates','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    reports=[]
    for folder in (a.layouts,a.previous,a.occlusion,a.templates):
        report=json.loads(bind(folder/'validation.json'));assert report['passed'];reports.append(report)
        for path,digest in report['source_bindings'].items():bind(Path(path),digest)
    programs={(r['class_id'],r['fine']):r for r in json.loads(bind(a.layouts/'new-programs.json'))}
    models={(r['class_id'],r['fine']):r for r in json.loads(bind(a.templates/'rows.json'))}
    observed=json.loads(bind(a.occlusion/'cases.json'));assert reports[2]['weighted_occluded_rows']==0
    by_match={m:[c for c in observed if c['match']==m] for m in range(14)}
    sources=[ROOT/'src'/name for name in ('PunchOutNativeRowStorage.c','PunchOutNativeRowLookup.c',
        'PunchOutNativeRowPredict.c','PunchOutNativeRowExtended.c')]
    for path in [*sources,*[ROOT/'src'/name for name in ('PunchOutNativeRowStorage.h','PunchOutNativeRowLookup.h',
        'PunchOutNativeRowPredict.h','PunchOutNativeRowExtended.h','PlayableNativeRows.c')],
        ROOT/'kernel/spiram.s',ROOT/'tools/test_native_direct_metadata.py',ROOT/'tools/pose_avr_test_cpu.py',
        ROOT/'tools/test_native_packet_raster.py',Path(__file__)]:bind(path)
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim=out/'extended.c';shim.write_text('''#include <string.h>
#include "PunchOutNativeDirectMetadata.h"
#include "PunchOutNativeRowExtended.h"
#include "PunchOutNativeRowPredict.h"
#ifndef __AVR__
u8 image[131072],po_epoch;
u8 PO_NativeRowStorage_Epoch(void){return po_epoch;}
u8 PO_NativeRowStorage_ReadPhysical(u32 a,u8 *to,u8 n){
 if(!n || a>=131072UL || a+n>131072UL || (u32)(u16)a+n>65536UL)return 0;
 memcpy(to,image+a,n);return 1;
}
#else
volatile u8 po_epoch;
#endif
u8 resolve(PO_NativeRowStorage *s,const u8 *key,const u8 *fg,u16 length,PO_NativeRowProgram *to){
 PO_NativeRowSelection selection;PO_NativeRowProgram value={0};
 if(!PO_NativeRowExtended_Find(s,key,fg,length,&selection))return 0;
 if(!(selection.flags&PO_ROW_SELECTION_BLANK) && !PO_NativeRowPredict_DecodeStorage(s,selection.address,
   selection.bytes,selection.count,selection.index,&value))return 0;
 if(s->error)return 0;
 *to=value;return 1;
}
u8 error_of(PO_NativeRowStorage *s){return s->error;}
''')
    flags=['-I'+str(out),'-I'+str(ROOT/'src'),'-DPO_T3_CROWD_SLOT_BYTES=704','-DPO_NATIVE_ROW_STORAGE=1']
    library=out/'extended.so'
    subprocess.run([host_compiler(),'-O2','-shared','-fPIC',*flags,*map(str,sources),str(shim),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));memory=(C.c_ubyte*131072).in_dll(lib,'image')
    init=lib.PO_NativeDirectMetadata_Init;init.argtypes=[C.c_void_p,C.c_void_p];init.restype=C.c_ubyte
    resolve=lib.resolve;resolve.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p,C.c_uint16,C.c_void_p];resolve.restype=C.c_ubyte
    error=lib.error_of;error.argtypes=[C.c_void_p];error.restype=C.c_ubyte
    state=(C.c_ubyte*80)();cache=(C.c_ubyte*18)();output=(C.c_ubyte*32)()
    sp=C.cast(C.byref(state,8),C.c_void_p);cp=C.cast(C.byref(cache,1),C.c_void_p);op=C.cast(C.byref(output,8),C.c_void_p)
    def start(image):
        memory[:]=image;state[:]=b'\xa5'*80;cache[:]=b'\xa5'*18;assert init(sp,cp)
    def get(key,fg):
        output[:]=b'\xa5'*32;ok=resolve(sp,key,fg,len(fg),op)
        assert not error(sp) and output[:8]==output[24:]==[165]*8 and cache[0]==cache[17]==165
        if not ok:assert bytes(output)==b'\xa5'*32;return None
        return bytes(output[8:24])
    counts=Counter();fixtures=[];rng=random.Random(0x4695501)
    for case in reports[0]['cases']:
        match=case['match'];image=bind(a.layouts/f'fight-{match:02}.bin',case['sha256'])
        old=bind(a.previous/f'fight-{match:02}.bin');old_layout=json.loads(bind(a.previous/f'fight-{match:02}.json'))
        old_stream=b''.join(old[s['address']:s['address']+s['bytes']] for s in old_layout['native_row_lookup']['segments'])
        old_queries=queries(old_stream);start(old);expected=[get(key,fg) for key,fg in old_queries]
        start(image)
        for (key,fg),wanted in zip(old_queries,expected):assert get(key,fg)==wanted,(match,key.hex());counts['old_queries_unchanged']+=1
        current=[]
        for (gid,fine),row in programs.items():
            for origin in range(9,17):
                key=struct.pack('<HHBBB',gid,0,fine,origin,0);wanted=packed(row)
                assert get(key,b'')==wanted;counts['new_origin_queries']+=1
                if origin==11:current.append((key,b'',wanted))
        for c in by_match[match]:
            key=struct.pack('<HHBBB',c['class_id'],0,c['fine'],c['first']['origin'],0)
            fg=bytes.fromhex(c['first']['full_foreground']);wanted=packed(programs[c['class_id'],c['fine']])
            assert get(key,fg)==wanted and safe(c['class_id'],c['fine'],c['first']['origin'],fg,c['width'])
            counts['executed_composition_queries']+=1;counts['executed_composition_rows']+=c['observations']
        # Inputs are semantic keys, never trace IDs. Exercise flips, priority,
        # fine Y, all banks, viewport positions, rectangle edges and order.
        fuzz=[]
        for trial in range(4096):
            gid,fine=rng.choice(list(programs));origin=rng.randrange(9,17);scroll=rng.randrange(128,225)
            key=struct.pack('<HHBBB',gid,0,fine,origin,0);fg=bytearray((match,scroll))
            for _ in range(rng.randrange(1,9)):
                fg+=bytes((rng.randrange(32),rng.randrange(256),rng.randrange(8),rng.randrange(8)*32|rng.randrange(4),rng.randrange(9,240)))
            fg=bytes(fg);accepted=safe(gid,fine,origin,fg,models[gid,fine]['width'])
            wanted=packed(programs[gid,fine]) if accepted else None
            assert get(key,fg)==wanted,(match,'guard',key.hex(),fg.hex());counts['foreground_fuzz']+=1
            counts['foreground_fuzz_accepted' if accepted else 'foreground_fuzz_rejected']+=1
            fuzz.append((key,fg,wanted))
        # A front rectangle touching either edge is safe; one pixel inside
        # must fail atomically, regardless of pattern transparency or color.
        gid,fine=215,0;origin=11;width=models[gid,fine]['width'];left=88;key=struct.pack('<HHBBB',gid,0,fine,origin,0)
        for attr in (0,32,64,96,128,160,192,224):
            for x in (left-8,left-7,left+width-1,left+width):
                fg=bytes((match,176,31,255,7,attr,x+16))
                wanted=packed(programs[gid,fine]) if safe(gid,fine,origin,fg,width) else None
                assert get(key,fg)==wanted;fuzz.append((key,fg,wanted));counts['edge_priority_queries']+=1
        invalid=[(struct.pack('<HHBBB',244,0,0,11,0),b''),
            (struct.pack('<HHBBB',215,1,0,11,16),b''),(struct.pack('<HHBBB',215,0,8,11,0),b''),
            (struct.pack('<HHBBB',215,0,0,8,0),b''),(key,b'\0'),(key,bytes((match,176))),
            (key,bytes((match,176,32,0,0,32,100))),(key,bytes((match,176,0,0,8,32,100))),
            (key,bytes((match,176,0,0,0,4,100))),(key,bytes((match,176,0,0,0,32,240))),
            (key,bytes(((match+1)%14,176,0,0,0,32,100)))]
        for key,fg in invalid:assert get(key,fg) is None;counts['malformed_rejections']+=1
        sampled=rng.sample(fuzz,32)+[(key,fg,None) for key,fg in invalid]
        fixtures.append((match,image,current+sampled))
        print('PASS extended host rows',match,len(old_queries),'old;',len(current),'new;4096 fuzz',flush=True)
    # Exercise the real instructions at every selected calibration PC. The
    # mutable registers test normal/tired colors and arbitrary palette values.
    old_program,old_symbols=load(ROOT/'build/native-components-avr-v42/Playable.elf')
    new_program,new_symbols=load(a.layouts/'extension.elf')
    extension_base=reports[0]['calibration_extension_base']
    new_end=max(new_program)+new_program[max(new_program)][2]
    font_program=dict(old_program);font_program.update(new_program)
    for (gid,fine),row in programs.items():
        pc,offset=row['draws'][0]
        for trial in range(4):
            mem=bytearray(rng.randbytes(65536));before=bytes(mem);target=0x900
            registers={reg:rng.randrange(256) for reg in REGS.values()}
            if trial<2:registers={REGS[color]:(134 if trial and color==0 else color) for color in REGS}
            registers.update({3:0,4:target&255,5:target>>8,28:(target+offset)&255,29:(target+offset)>>8})
            touched=[]
            _,cycles,_,writes,_=run(font_program,pc*2,mem,0,0,0,0,registers=registers,
                preserved_registers=tuple(i for i in range(32) if i not in (21,26,27,30,31)),
                instruction_hook=lambda address,*rest:touched.append(address))
            # Old drawing entries must not escape into the unrelated frontend
            # instructions overwritten by this deliberately separate overlay.
            assert all(at<extension_base if pc*2<extension_base else extension_base<=at<new_end for at in touched)
            expected=bytearray(before[target:target+224]);addresses=set()
            for x,color,_ in models[gid,fine]['points']:expected[x]=registers[REGS[color]];addresses.add(target+x)
            assert cycles==77 and mem[target:target+224]==expected and set(writes)==addresses,(gid,fine,pc)
            counts['calibrated_font_AVR_cases']+=1
    compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0];compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        (out/'compat.h').write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        compat=['-include',str(out/'compat.h')];bind(out/'compat.h')
    objects=[];avr_flags=['-mmcu=atmega644','-Os','-flto','-ffunction-sections','-fdata-sections',*flags,'-I'+str(ROOT/'kernel')]
    for path in [*sources,ROOT/'src/PlayableNativeRows.c',ROOT/'kernel/spiram.s',shim]:
        obj=out/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else compat
        subprocess.run([tool('avr-gcc'),*avr_flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj)
    elf,binary=out/'metadata.elf',out/'metadata.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-flto',
        '-Wl,--gc-sections,--relax,-e,PO_NativeDirectMetadata_Init,-u,resolve',
        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0')
    mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
    max_stack=max_clocks=avr_calls=0;minimum_gap=999999
    def call(name,args):
        nonlocal max_stack,max_clocks,avr_calls,minimum_gap
        registers={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(registers);registers.update(args);final={}
        value,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=registers,registers_out=final,
            flash=flash,hardware_stack=True,io_read=bus.read,io_write=bus.write,max_steps=1000000)
        assert final[1]==0 and all(final[i]==v for i,v in saved.items() if i not in args)
        assert mem[0x5d]|mem[0x5e]<<8==4351
        assert all(0x20<=at<0x60 or 0x700<=at<0x71c or 0xa00<=at<0xa10 or 0xb00<=at<0xb10 or 0xf00<=at<=4351 for at in writes)
        stack=[at for at in writes if 0xf00<=at<=4351]
        max_stack=max(max_stack,4352-min(stack) if stack else 0);max_clocks=max(max_clocks,clocks)
        minimum_gap=min(minimum_gap,bus.minimum_read_gap);avr_calls+=1
        return value
    for match,image,qq in fixtures:
        bus=TimedSPI(bytearray(image),mem);mem[0x6ff:0x71d]=b'\xa5'*30;mem[0x9ff:0xa11]=b'\xa5'*18
        assert call('PO_NativeDirectMetadata_Init',{24:0,25:7,22:0,23:10})
        for key,fg,expected in qq:
            mem[0x780:0x787]=key;mem[0x800:0x800+len(fg)]=fg;mem[0xaff:0xb11]=b'\xa5'*18
            value=call('resolve',{24:0,25:7,22:0x80,23:7,20:0,21:8,18:len(fg)&255,19:len(fg)>>8,16:0,17:11})
            assert bool(value)==(expected is not None),(match,key.hex(),fg.hex())
            assert mem[0xaff:0xb11]==(b'\xa5'+expected+b'\xa5' if expected is not None else b'\xa5'*18)
            assert mem[0x780:0x787]==key and mem[0x800:0x800+len(fg)]==fg
            assert mem[0x6ff]==mem[0x71c]==mem[0x9ff]==mem[0xa10]==165;counts['AVR_selection_queries']+=1
        print('PASS extended AVR SPI rows',match,len(qq),'queries',flush=True)
    for path in (shim,library,elf,binary,out/'uzebox.h'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=compiler,LTO=True,
        new_classes=29,new_programs=len(programs),counts=dict(counts),physical_kernel_SPI=True,
        minimum_SPI_read_gap=minimum_gap,maximum_component_stack_bytes=max_stack,maximum_call_clocks=max_clocks,
        linked_metadata_test_text_bytes=binary.stat().st_size,calibrated_row_clocks=77,
        font_addresses_final=False,whole_fight_foreground_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
