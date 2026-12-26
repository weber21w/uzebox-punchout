#!/usr/bin/env python3
"""Compare PN52 selection/operands against PN45, including actual AVR SPI.

Record IDs are inverted only in the test oracle. The C consumer receives
NR52 bytes from its allocated image, with no translated metadata backend.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import host_compiler, tool
from pose_avr_test_cpu import load, run
from test_native_packet_raster import TimedSPI

ROOT = Path(__file__).resolve().parents[1]


def queries(raw):
    logical = raw[20:]
    classes, dictionary = struct.unpack_from('<H', raw, 6)[0], struct.unpack_from('<H', raw, 14)[0]
    word = lambda at: struct.unpack_from('<H', logical, at)[0]
    widths = logical[2*(classes+1):3*(classes+1)]
    result = set()
    for root in range(1, classes+1):
        pointer = word(root*2)
        if not pointer:continue
        entries = []
        if pointer&32768:entries.append((0, 0, 255, []))
        else:
            count = logical[pointer];at = pointer+1
            for _ in range(count):
                other = logical[at];at += 1
                if other == 255:other = word(at);at += 2
                flags = logical[at];at += 1
                relative = logical[at] if flags&1 else 0;at += bool(flags&1)
                at += bool(flags&2)
                origin = logical[at] if flags&4 else 255;at += bool(flags&4)
                at += 2
                foregrounds = []
                if flags&8:
                    ep = word(at);at += 2
                    n = logical[ep];ep += 1
                    for _ in range(n):
                        fid, anchor, mask, size = logical[ep:ep+4];ep += 4+size
                        fp = word(dictionary+fid*2)
                        fg = bytes((raw[4],))+logical[fp+1:fp+1+logical[fp]]
                        foregrounds.append((anchor, fg))
                entries.append((other, relative if relative<128 else relative-256, origin, foregrounds))
        for other, relative, origin, foregrounds in entries:
            is_mac = bool(widths[root]&64)
            anchors = range(9,17) if is_mac else (*range(8), *range(16,33))
            for anchor in anchors:
                if origin != 255 and anchor != origin:continue
                mac, ref, mo, ro = (root,other,anchor,anchor+relative if other else 0) if is_mac else (0,root,0,anchor)
                if not 0<=ro<=255:continue
                for fine in range(8):
                    key = struct.pack('<HHBBB',mac,ref,fine,mo,ro)
                    result.add((key,b''))
                    for position,fg in foregrounds:
                        if position == anchor:result.add((key,fg))
    return sorted(result)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('layouts','original','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--lto',action='store_true')
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    manifest=json.loads(bind(a.layouts/'validation.json'));assert manifest['passed'] and manifest['metadata_format']=='NR52'
    for path,digest in manifest['source_bindings'].items():bind(Path(path),digest)
    sources=[ROOT/'src'/name for name in ('PunchOutNativeRowStorage.c','PunchOutNativeRowLookup.c','PunchOutNativeRowPredict.c')]
    for path in [Path(__file__),*sources,*[ROOT/'src'/name for name in ('PunchOutNativeDirectMetadata.h',
        'PunchOutNativeRowStorage.h','PunchOutNativeRowLookup.h','PunchOutNativeRowPredict.h','PlayableNativeRows.c')],
        ROOT/'kernel/spiram.s',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/test_native_packet_raster.py']:bind(path)
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim=out/'metadata.c';shim.write_text('''#include <string.h>
#include "PunchOutNativeDirectMetadata.h"
#include "PunchOutNativeRowLookup.h"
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
 PO_NativeRowSelection selected;PO_NativeRowProgram value={0};
 if(!PO_NativeRowLookup_Find(s,key,fg,length,&selected))return 0;
 if(!(selected.flags&PO_ROW_SELECTION_BLANK) && !PO_NativeRowPredict_DecodeStorage(s,selected.address,
   selected.bytes,selected.count,selected.index,&value))return 0;
 if(s->error)return 0;
 *to=value;return 1;
}
u8 error_of(PO_NativeRowStorage *s){return s->error;}
''')
    flags=['-I'+str(out),'-I'+str(ROOT/'src'),'-DPO_T3_CROWD_SLOT_BYTES=704','-DPO_NATIVE_ROW_STORAGE=1']
    library=out/'metadata.so'
    subprocess.run([host_compiler(),'-O2','-shared','-fPIC',*flags,*map(str,sources),str(shim),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));memory=(C.c_ubyte*131072).in_dll(lib,'image')
    init=lib.PO_NativeDirectMetadata_Init;legacy=lib.PO_NativeRowStorage_Init
    for fn in (init,legacy):fn.argtypes=[C.c_void_p,C.c_void_p];fn.restype=C.c_ubyte
    read=lib.PO_NativeRowStorage_Read;read.argtypes=[C.c_void_p,C.c_uint16,C.c_void_p];read.restype=C.c_ubyte
    resolve=lib.resolve;resolve.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p,C.c_uint16,C.c_void_p];resolve.restype=C.c_ubyte
    error=lib.error_of;error.argtypes=[C.c_void_p];error.restype=C.c_ubyte
    state=(C.c_ubyte*80)();cache=(C.c_ubyte*18)();output=(C.c_ubyte*32)()
    sp=C.cast(C.byref(state,8),C.c_void_p);cp=C.cast(C.byref(cache,1),C.c_void_p);op=C.cast(C.byref(output,8),C.c_void_p)
    def start(image,constructor):
        memory[:]=image;state[:]=b'\xa5'*80;cache[:]=b'\xa5'*18
        assert constructor(sp,cp)
    def get(key,fg):
        output[:]=b'\xa5'*32
        ok=resolve(sp,key,fg,len(fg),op)
        assert not error(sp) and output[:8]==output[24:]==[165]*8
        assert cache[0]==cache[17]==165
        if not ok:assert bytes(output)==b'\xa5'*32;return None
        return bytes(output[8:24])
    host_bytes=host_queries=accepted=0;fixtures=[]
    for case in manifest['cases']:
        match=case['match'];image=bind(a.layouts/f'fight-{match:02}.bin',case['sha256'])
        old_layout=json.loads(bind(a.original/f'fight-{match:02}.json'))
        old=bind(a.original/f'fight-{match:02}.bin',old_layout['sha256'])
        raw=bind(a.layouts/f'lookup-{match:02}.bin');assert raw[:4]==b'NR52'
        ids={int(k):v for k,v in json.loads(bind(a.layouts/f'virtual-to-id-{match:02}.json')).items()}
        qq=queries(raw);start(old,legacy);expected=[]
        for key,fg in qq:
            value=get(key,fg)
            if value is not None and value[15]&1:
                normal,tired=struct.unpack_from('<II',value)
                value=struct.pack('<II',ids[normal],ids[tired])+value[8:]
            expected.append(value)
        assert not init(sp,cp)
        start(image,init);assert not legacy(sp,cp)
        for at,value in enumerate(raw[20:]):
            to=C.c_ubyte(165);assert read(sp,at,C.byref(to)) and to.value==value;host_bytes+=1
        for (key,fg),value in zip(qq,expected):
            assert get(key,fg)==value,(match,key.hex(),fg.hex());host_queries+=1;accepted+=value is not None
        fixtures.append((match,image,list(zip(qq,expected))))
        print('PASS host metadata',match,len(qq),'queries',flush=True)
    compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0]
    compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        (out/'compat.h').write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        compat=['-include',str(out/'compat.h')];bind(out/'compat.h')
    objects=[];avr_flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections',*flags,'-I'+str(ROOT/'kernel')]
    if a.lto:avr_flags+=['-flto']
    for path in [*sources,ROOT/'src/PlayableNativeRows.c',ROOT/'kernel/spiram.s',shim]:
        obj=out/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else compat
        subprocess.run([tool('avr-gcc'),*avr_flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj)
    elf,binary=out/'metadata.elf',out/'metadata.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',*(['-flto'] if a.lto else []),
        '-Wl,--gc-sections,--relax,-e,PO_NativeDirectMetadata_Init,-u,resolve,-u,PO_NativeRowStorage_Init',
        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');rng=random.Random(0x4695212)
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
    samples=0
    for match,image,qq in fixtures:
        bus=TimedSPI(bytearray(image),mem);mem[0x6ff:0x71d]=b'\xa5'*30;mem[0x9ff:0xa11]=b'\xa5'*18
        assert call('PO_NativeDirectMetadata_Init',{24:0,25:7,22:0,23:10})
        assert not call('PO_NativeRowStorage_Init',{24:0,25:7,22:0,23:10})
        good=[q for q in qq if q[1] is not None];bad=[q for q in qq if q[1] is None]
        selected=rng.sample(good,min(48,len(good)))+rng.sample(bad,min(16,len(bad)))
        assert good
        for (key,fg),expected in selected:
            mem[0x780:0x787]=key;mem[0x800:0x800+len(fg)]=fg;mem[0xaff:0xb11]=b'\xa5'*18
            value=call('resolve',{24:0,25:7,22:0x80,23:7,20:0,21:8,18:len(fg)&255,19:len(fg)>>8,16:0,17:11})
            assert bool(value)==(expected is not None)
            assert mem[0xaff:0xb11]==(b'\xa5'+expected+b'\xa5' if expected is not None else b'\xa5'*18)
            assert mem[0x780:0x787]==key and mem[0x800:0x800+len(fg)]==fg
            assert mem[0x6ff]==mem[0x71c]==mem[0x9ff]==mem[0xa10]==165;samples+=1
        print('PASS AVR metadata',match,len(selected),'queries',flush=True)
    for path in (shim,library,elf,binary,out/'uzebox.h'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=compiler,LTO=a.lto,
        format='PN52/NR52',host_logical_bytes=host_bytes,host_selection_queries=host_queries,host_accepted_queries=accepted,
        AVR_selection_queries=samples,AVR_calls=avr_calls,physical_kernel_SPI=True,minimum_SPI_read_gap=minimum_gap,
        maximum_component_stack_bytes=max_stack,maximum_call_clocks=max_clocks,linked_test_text_bytes=binary.stat().st_size,
        legacy_constructors_reject_direct_images=True,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS direct metadata',host_queries,samples,flush=True)


if __name__=='__main__':main()
