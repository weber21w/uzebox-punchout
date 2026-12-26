#!/usr/bin/env python3
"""Test PH48 exact lookup and partial-row encoding as host C and AVR code."""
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

ROOT=Path(__file__).resolve().parents[1]


class State(C.Structure):
    _fields_=[('table',C.c_void_p),('rgb',C.c_void_p),('tired',C.c_ubyte)]


class Slots(C.Structure):
    _fields_=[('key',C.c_uint16*2),('count',C.c_ubyte)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--rows',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--lto',action='store_true')
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    out=a.output.resolve()
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def bind(path):
        raw=path.read_bytes()
        bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest()
        return raw
    manifest=json.loads(bind(a.source/'validation.json'))
    rows_manifest=json.loads(bind(a.rows/'validation.json'))
    assert manifest['passed'] and manifest['format']=='PH48' and rows_manifest['passed']
    for report in (manifest,rows_manifest):
        for path,digest in report['source_bindings'].items():
            assert hashlib.sha256(bind(Path(path))).hexdigest()==digest,path
    (out/'avr').mkdir(exist_ok=True)
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    (out/'avr/pgmspace.h').write_text('''#pragma once
#ifdef __AVR__
#include_next <avr/pgmspace.h>
#else
#include <stdint.h>
#define PROGMEM
#define pgm_read_byte(p) (*(const uint8_t *)(p))
#define pgm_read_word(p) (*(const uint16_t *)(p))
#endif
''')
    shim=out/'palette.c'
    shim.write_text('''#include "PunchOutNativePalette.h"
u8 state_size(void){return sizeof(PO_NativePalette);}
u8 slots_size(void){return sizeof(PO_NativePaletteSlots);}
''')
    source=ROOT/'src/PunchOutNativePalette.c'
    bind(source)
    bind(ROOT/'src/PunchOutNativePalette.h')
    bind(Path(__file__))
    includes=['-I'+str(out),'-I'+str(ROOT/'src')]
    subprocess.run([host_compiler(),'-O2','-fPIC','-shared',*includes,str(source),str(shim),'-o',str(out/'palette.so')],check=True)
    lib=C.CDLL(str(out/'palette.so'))
    init=lib.PO_NativePalette_Init
    init.argtypes=[C.c_void_p,C.c_void_p,C.c_uint16,C.c_void_p,C.c_ubyte]
    init.restype=C.c_ubyte
    find=lib.PO_NativePalette_Find
    find.argtypes=[C.c_void_p,C.c_uint16]
    find.restype=C.c_uint16
    span=lib.PO_NativePalette_EncodeSpan
    span.argtypes=[C.c_void_p,C.c_void_p,C.c_ubyte,C.c_void_p,C.c_void_p]
    span.restype=C.c_ubyte
    assert lib.state_size()==C.sizeof(State) and lib.slots_size()==C.sizeof(Slots)
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections',*includes]
    if a.lto:
        flags.append('-flto')
    objects=[]
    for path in (source,shim):
        obj=out/(path.stem+'.o')
        subprocess.run([tool('avr-gcc'),*flags,'-c',str(path),'-o',str(obj)],check=True)
        objects.append(obj)
    elf=out/'palette.elf'
    roots='PO_NativePalette_Init,PO_NativePalette_Find,PO_NativePalette_EncodeSpan,state_size,slots_size'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',*(['-flto'] if a.lto else []),
                    '-Wl,--gc-sections,--relax,-e,PO_NativePalette_Init',
                    *['-Wl,-u,'+name for name in roots.split(',')],*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(out/'palette.bin')],check=True)
    program,symbols=load(elf)
    flash=(out/'palette.bin').read_bytes().ljust(65536,b'\0')
    sections=subprocess.check_output([tool('avr-size'),'-A',str(elf)],text=True)
    sizes={line.split()[0]:int(line.split()[1]) for line in sections.splitlines()
           if line.startswith('.') and len(line.split())>=2}
    assert sizes.get('.data',0)==sizes.get('.bss',0)==0
    mem=bytearray(65536)
    mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
    rng=random.Random(0x4694801)
    timings={}
    def call(name,regs):
        saved={i:rng.randrange(256) for i in (*range(2,18),28,29)}
        saved.update(regs)
        final={}
        result=run(program,symbols[name],mem,0,0,0,0,registers=saved,registers_out=final,
                   flash=flash,hardware_stack=True,max_steps=50000)
        assert final[1]==0 and all(final[k]==v for k,v in saved.items() if k not in regs)
        assert (mem[0x5d]|mem[0x5e]<<8)==4351
        assert all(0x5d<=at<=0x5f or 0x700<=at<0x705 or 0x720<=at<0x725 or
                   0x800<=at<0x8f0 or 0x900<=at<0x950 or 0x1000<=at<=0x10ff for at in result[3]), name
        stack=[at for at in result[3] if 0x1000<=at<=0x10ff]
        item=timings.setdefault(name,dict(calls=0,max_clocks=0,max_stack_bytes=0))
        item['calls']+=1
        item['max_clocks']=max(item['max_clocks'],result[1])
        item['max_stack_bytes']=max(item['max_stack_bytes'],4352-min(stack) if stack else 0)
        return final[24]|(final[25]<<8),result[1]
    assert call('state_size',{})[0]&255==5
    assert call('slots_size',{})[0]&255==5
    def setup(table,rgb,mode):
        mem[0x300:0x600]=rgb
        mem[0x600:0x6cc]=table
        mem[0x6ff:0x706]=b'\xa5'*7
        ok=call('PO_NativePalette_Init',{24:0,25:7,22:0,23:6,20:204,21:0,18:0,19:3,16:mode})[0]&255
        assert mem[0x6ff]==mem[0x705]==165
        if not ok:
            assert mem[0x6ff:0x706]==b'\xa5'*7
        return ok
    def avr_find(key):
        return call('PO_NativePalette_Find',{24:0,25:7,22:key&255,23:key>>8})
    def avr_span(pixels,slots,expected,inplace=False):
        n=len(pixels)//3
        assert len(pixels)==n*3 and n<=80
        mem[0x720:0x725]=struct.pack('<HHB',*slots)
        mem[0x7ff:0x8f1]=b'\xa5'*242
        mem[0x800:0x800+len(pixels)]=pixels
        at=0x800 if inplace else 0x900
        # The nonoverlapping output is adjacent to, not inside, the source.
        if not inplace:
            mem[0x8ff:0x951]=b'\xa5'*82
        before=bytes(mem[0x720:0x725])
        value,clocks=call('PO_NativePalette_EncodeSpan',{
            24:0,25:7,22:0,23:8,20:n,18:0x20,19:7,16:at&255,17:at>>8})
        ok=value&255
        assert bool(ok)==(expected is not None)
        assert mem[0x7ff]==mem[0x8f0]==165
        if not inplace:
            assert mem[0x8ff]==mem[0x950]==165
            assert mem[0x800:0x800+len(pixels)]==pixels
        if expected is None:
            assert mem[0x720:0x725]==before
        else:
            codes,keys=expected
            assert mem[at:at+n]==codes
            got=struct.unpack('<HHB',mem[0x720:0x725])
            assert got[2]==len(keys) and list(got[:len(keys)])==keys
        return clocks
    host_keys=host_rows=avr_keys=avr_spans=0
    row_timings=[]
    all_inputs=[]
    for item in manifest['cases']:
        match=item['match']
        table=bind(a.source/f'palette-{match:02}.bin')
        meta=json.loads(bind(a.source/f'palette-{match:02}.json'))
        mapping={int(k):v for k,v in meta['mapping'].items()}
        colors=[tuple(c) for c in meta['colors']]
        color_ids={c:i for i,c in enumerate(colors)}
        blank=meta['blank_key']
        blue_id=blank&15
        packets=bind(a.rows/f'rows-{match:02}.bin')
        paths=[Path(p) for p in rows_manifest['source_bindings'] if Path(p).name==f'paired-rows-{match:02}.bin']
        assert len(paths)==1
        raw=bind(paths[0])
        row_count=len(raw)//448
        assert row_count==rows_manifest['cases'][match]['rows']
        corpus=[]
        at=0
        for index in range(row_count):
            row=raw[index*448:(index+1)*448]
            phase=packets[at]&3
            rare_count=packets[at]>>2
            at+=81+2*rare_count
            pixels=bytes([blue_id])*8+bytes(color_ids[pair] for pair in zip(row[:224],row[224:]))+bytes([blue_id])*10
            pixels=pixels[phase:phase+240]
            keys=[pixels[k]|pixels[k+1]<<4|pixels[k+2]<<8 for k in range(0,240,3)]
            rare=[]
            codes=[]
            for key in keys:
                code=mapping.get(key)
                if code is None:
                    if key not in rare:
                        rare.append(key)
                    code=240+rare.index(key)
                codes.append(code)
            assert len(rare)==rare_count<=2
            corpus.append((pixels,bytes(codes),rare,row,phase))
        assert at==len(packets)
        all_inputs.append((table,meta,corpus))
        for mode in (0,1):
            rgb=bind(a.source/f'rgb-{match:02}-{mode}.bin')
            tb=(C.c_ubyte*204).from_buffer_copy(table)
            rg=(C.c_ubyte*768).from_buffer_copy(rgb)
            state=State()
            assert init(C.byref(state),tb,204,rg,mode) and setup(table,rgb,mode)
            for key in range(4096):
                want=mapping.get(key,256)
                assert find(C.byref(state),key)==want,(match,mode,key,'host lookup')
                value,_=avr_find(key)
                assert value==want,(match,mode,key,'AVR lookup',value,want)
                host_keys+=1
                avr_keys+=1
            for key in (4096,65535):
                assert find(C.byref(state),key)==256 and avr_find(key)[0]==256
            # The video ISR owns these six cells. Their contents must never
            # affect a fixed lookup, including unknown-key hash collisions.
            for code in (240,241):
                for plane in range(3):
                    rg[plane*256+code]^=255
                    mem[0x300+plane*256+code]^=255
            for key in range(4096):
                want=mapping.get(key,256)
                assert find(C.byref(state),key)==want
                if key%257==0:
                    assert avr_find(key)[0]==want
            for index,(pixels,codes,rare,row,phase) in enumerate(corpus):
                source_buffer=(C.c_ubyte*242).from_buffer_copy(b'\xa5'+pixels+b'\xa5')
                destination=(C.c_ubyte*82).from_buffer_copy(b'\xa5'*82)
                slots=Slots((0xa5a5,0xa5a5),0)
                assert span(C.byref(state),C.byref(source_buffer,1),80,C.byref(slots),C.byref(destination,1))
                assert bytes(destination)==b'\xa5'+codes+b'\xa5'
                assert slots.count==len(rare) and list(slots.key[:slots.count])==rare
                assert bytes(source_buffer)==b'\xa5'+pixels+b'\xa5'
                # Independent captured pixels, not just matching the hash model.
                full=[colors[(key>>(4*k))&15][mode] for code in codes for key in
                      ([slots.key[code-240]] if code in (240,241) else [meta['inverse'][code]]) for k in range(3)]
                expect=bytes([colors[blue_id][mode]])*8+row[mode*224:(mode+1)*224]+bytes([colors[blue_id][mode]])*8
                assert bytes(([colors[blue_id][mode]]*phase+full)[:240])==expect
                host_rows+=1
                if index%256==0 or index==len(corpus)-1:
                    cost=avr_span(pixels,(0xa5a5,0xa5a5,0),(codes,rare))
                    avr_span(pixels,(0xa5a5,0xa5a5,0),(codes,rare),True)
                    avr_spans+=2
                    row_timings.append(dict(match=match,tired=bool(mode),row=index,triplets=80,clocks=cost))
                    occupied=[k for k in range(80) if any(pixels[k*3+j]!=blue_id for j in range(3))]
                    first,end=(occupied[0],occupied[-1]+1) if occupied else (0,0)
                    subpixels=pixels[first*3:end*3]
                    subkeys=[]
                    subcodes=[]
                    for k in range(first*3,end*3,3):
                        key=pixels[k]|pixels[k+1]<<4|pixels[k+2]<<8
                        code=mapping.get(key)
                        if code is None:
                            if key not in subkeys:
                                subkeys.append(key)
                            code=240+subkeys.index(key)
                        subcodes.append(code)
                    cost=avr_span(subpixels,(0xa5a5,0xa5a5,0),(bytes(subcodes),subkeys))
                    avr_spans+=1
                    row_timings.append(dict(match=match,tired=bool(mode),row=index,
                                            cropped=True,triplets=end-first,clocks=cost))
            print('PASS',match,mode,'4096 AVR keys,',len(corpus),'host captured rows',flush=True)
    # Partial spans, existing slots, failure propagation and in-place success.
    table,meta,corpus=all_inputs[0]
    rgb=(a.source/'rgb-00-0.bin').read_bytes()
    assert setup(table,rgb,0)
    keys=set(map(int,meta['mapping']))
    count=len(meta['colors'])
    rare=[k for k in range(4096) if (k&15)<count and ((k>>4)&15)<count and (k>>8)<count and k not in keys]
    def unpack(keys):
        return bytes((key>>(4*i))&15 for key in keys for i in range(3))
    malformed=0
    for n in (0,1,2,8,16,22,40,80):
        for key in (meta['blank_key'],*list(keys)[:8]):
            pixels=unpack([key]*n)
            want=bytes([int(meta['mapping'][str(key)])]*n)
            for inplace in (False,True):
                cost=avr_span(pixels,(0xa5a5,0xa5a5,0),(want,[]),inplace)
                avr_spans+=1
                row_timings.append(dict(match=0,tired=False,uniform=True,triplets=n,clocks=cost))
    for initial in (0,1,2):
        sequence=[rare[0],rare[1]] if initial<2 else [rare[0],rare[1],rare[2]]
        pixels=unpack(sequence)
        slots=(rare[0],rare[1],initial)
        expect=(bytes((240,241)),rare[:2]) if initial<2 else None
        avr_span(pixels,slots,expect)
        avr_spans+=1
    for pixels,slots in ((bytes((16,0,0)),(0,0,0)),(bytes((0,0,0)),(4096,0,1)),(bytes((0,0,0)),(0,0,3))):
        avr_span(pixels,slots,None)
        malformed+=1
    for offset,value in ((0,0),(4,0),(8,0),(8,17),(9,1),(7,255)):
        bad=bytearray(table)
        bad[offset]=value
        assert not setup(bad,rgb,0)
        malformed+=1
    assert not setup(table,rgb,2)
    assert setup(table,rgb,0)
    mem[0x720:0x725]=bytes(5)
    tests=[('PO_NativePalette_Init',{24:0,25:0,22:0,23:6,20:204,21:0,18:0,19:3,16:0},0),
           ('PO_NativePalette_Find',{24:0,25:0,22:0,23:0},256)]
    base={24:0,25:7,22:0,23:8,20:1,18:0x20,19:7,16:0,17:9}
    for change in ({24:0,25:0},{22:0,23:0},{20:81},{18:0,19:0},{16:0,17:0}):
        tests.append(('PO_NativePalette_EncodeSpan',base|change,0))
    tests.append(('PO_NativePalette_EncodeSpan',base|{22:0,23:0,20:0,16:0,17:0},1))
    for name,registers,want in tests:
        value,_=call(name,registers)
        assert (value if name.endswith('Find') else value&255)==want
        malformed+=1
    for path in (Path(__file__),source,ROOT/'src/PunchOutNativePalette.h',ROOT/'tools/pose_avr_test_cpu.py',
                 ROOT/'tools/build_native_palette_hash.py',out/'uzebox.h',out/'avr/pgmspace.h',shim,elf,out/'palette.bin'):
        bind(path)
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
                compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],LTO=a.lto,
                host_lookup_keys=host_keys,AVR_lookup_keys=avr_keys,host_captured_rows=host_rows,
                AVR_spans=avr_spans,malformed_cases=malformed,
                physical_AVR_stack=True,callee_saved_registers_verified=True,new_static_SRAM_bytes=0,
                preloaded_table_bytes=204,caller_state_bytes=5,slot_state_bytes=5,
                linked_test_text_bytes=len((out/'palette.bin').read_bytes()),timings=timings,
                span_timing_samples=row_timings,whole_bout_pacing_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS', {k:v for k,v in report.items() if k not in ('source_bindings','span_timing_samples')},flush=True)


if __name__=='__main__':
    main()
