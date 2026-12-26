#!/usr/bin/env python3
"""Execute optional exact glyph catalogs with real sparse-map/kernel SPI."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import zlib

from avr_tools import tool
from build_native_glyph_catalog import normalize
from pose_avr_test_cpu import load, run
from test_native_packet_raster import TimedSPI

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('layouts','states','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--full-match',type=int,default=11)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    manifest=json.loads(bind(a.layouts/'validation.json'));assert manifest['passed'] and manifest['extension_classes']
    for path,digest in manifest['source_bindings'].items():bind(Path(path),digest)
    states=json.loads(bind(a.states/'validation.json'));assert states['passed'] and states['optional_extension_enabled']
    for path,digest in states['source_bindings'].items():bind(Path(path),digest)
    keys=[bytes.fromhex(k) for k in json.loads(bind(a.layouts/'keys.json'))];ids={k:i+1 for i,k in enumerate(keys)}
    queries=[]
    for key in keys:
        flags,bank,n=key[:3];packed=0 if flags&128 else (n+3)//4
        palettes=bytes([(flags>>2)&3]*n) if flags&128 else bytes((key[3+i//4]>>(2*(i&3)))&3 for i in range(n))
        queries.append(dict(actor=flags&1,bank=bank,high=(flags>>1)&1,tiles=key[3+packed:],palettes=palettes,expected=ids[key],first=0))
    rng=random.Random(0x4695401);fuzz=[]
    for _ in range(256):
        q=dict(rng.choice(queries));tiles=bytearray(q['tiles']);pal=bytearray(q['palettes'])
        if rng.randrange(2):tiles[rng.randrange(len(tiles))]=rng.randrange(256)
        else:pal[rng.randrange(len(pal))]=rng.randrange(4)
        key,first=normalize(q['actor'],q['bank'],q['high'],tiles,pal)
        q.update(tiles=bytes(tiles),palettes=bytes(pal),expected=ids.get(key,65535) if key else 0,first=first);fuzz.append(q)
    all_states=json.loads(zlib.decompress(bind(a.states/'queries.json.z')))
    representatives={}
    for q in all_states:representatives.setdefault(q['expected'],q)
    selected=list(representatives.values())+rng.sample(all_states,min(64,len(all_states)))
    new_states=[q for q in selected if q['expected']>manifest['original_classes'] and q['expected']!=65535]
    assert {q['expected'] for q in new_states}==set(range(manifest['original_classes']+1,len(keys)+1))
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim=out/'state.c';shim.write_text('#include <uzebox.h>\nvolatile u8 po_epoch,po_error,po_opponent;\n')
    sources=[ROOT/'src'/name for name in ('PunchOutNativeGlyph.c','PunchOutNativeGlyphExtend.c',
        'PunchOutNativeGlyphBand.c','PunchOutNativeGlyphState.c','PlayableNativeGlyphExtend.c','PlayableStorage.c')]
    sources += [ROOT/'kernel/spiram.s',shim]
    compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0];compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        (out/'compat.h').write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        compat=['-include',str(out/'compat.h')];bind(out/'compat.h')
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-DPO_ROM_MAC_MOTION=1',
        '-DPO_NATIVE_TILE_STORAGE=1','-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')]
    objects=[]
    for source in sources:
        bind(source);obj=out/(source.stem+'.o');extra=['-x','assembler-with-cpp'] if source.suffix=='.s' else compat
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(source),'-o',str(obj)],check=True);objects.append(obj)
    elf,binary=out/'glyph.elf',out/'glyph.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',
        '-Wl,--gc-sections,--relax,-u,PO_NativeGlyph_SelectExtended,-u,PO_NativeGlyph_LineStateExtended,-e,PO_TableReset',
        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0')
    max_stack=select_max=line_max=raw_calls=line_calls=faults=0;min_gap=999999
    for case in manifest['cases']:
        match=case['match'];image=bytearray(bind(a.layouts/f'fight-{match:02}.bin',case['sha256']))
        mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
        data_start=symbols['__data_start']&65535;data_end=symbols['__data_end']&65535
        if data_end>data_start:mem[data_start:data_end]=flash[symbols['__data_load_start']:symbols['__data_load_end']]
        mem[symbols['po_opponent']&65535]=match
        bss_start=symbols['__bss_start']&65535;bss_end=symbols['__bss_end']&65535
        bus=TimedSPI(image,mem);armed=False
        def read(at,clock):
            nonlocal armed,faults
            value=bus.read(at,clock)
            if at==0x4e and armed:
                armed=False;faults+=1;e=symbols['po_epoch']&65535;mem[e]=(mem[e]+1)&255;value^=128
            return value
        def call(name,args):
            nonlocal max_stack,min_gap
            registers={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(registers);registers.update(args);final={}
            _,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=registers,registers_out=final,
                flash=flash,hardware_stack=True,io_read=read,io_write=bus.write,max_steps=200000)
            assert final[1]==0 and all(final[i]==v for i,v in saved.items() if i not in args)
            assert mem[0x5d]|mem[0x5e]<<8==4351
            assert all(0x20<=at<0x60 or data_start<=at<bss_end or 0x800<=at<0x822 or 0x840<=at<0x849 or 0xf00<=at<=4351 for at in writes)
            stack=[at for at in writes if 0xf00<=at<=4351]
            max_stack=max(max_stack,4352-min(stack) if stack else 0);min_gap=min(min_gap,bus.minimum_read_gap)
            assert not mem[symbols['po_error']&65535]
            return final[24]|final[25]<<8,clocks
        armed=True;call('PO_TableReset',{});assert not armed
        for index,q in enumerate(queries+(fuzz if match==a.full_match else [])):
            tiles,palettes=q['tiles'],q['palettes'];mem[0x7ff:0x823]=b'\xa5'*36
            mem[0x800:0x800+len(tiles)]=tiles;mem[0x811:0x811+len(palettes)]=palettes
            original=struct.pack('<HHBBBBB',0x800,0x811,len(tiles),q['bank'],q['high'],q['actor'],255)
            mem[0x83f:0x84a]=b'\xa5'+original+b'\xa5';armed=index%37==0
            value,clocks=call('PO_NativeGlyph_SelectExtended',{24:0x40,25:8})
            assert value==q['expected'] and mem[0x848]==q['first'],(match,index,value,q)
            assert mem[0x840:0x848]==original[:8] and mem[0x83f]==mem[0x849]==165
            assert mem[0x800:0x800+len(tiles)]==tiles and mem[0x811:0x811+len(palettes)]==palettes
            assert mem[0x7ff]==mem[0x822]==165;select_max=max(select_max,clocks);raw_calls+=1
            armed=False
        for index,q in enumerate(selected if match==a.full_match else new_states[:29]+selected[:1]):
            image[7962:8173]=bytes.fromhex(q['shadow']);mem[0x7ff:0x823]=b'\xa5'*36
            original=struct.pack('<HHBBBBB',0,0,42,q['bank'],255,q['actor'],37)
            mem[0x83f:0x84a]=b'\xa5'+original+b'\xa5';armed=index%13==0
            value,clocks=call('PO_NativeGlyph_LineStateExtended',{24:0x40,25:8,22:q['band'],20:q['scroll'],18:0,19:8,16:q['incoming_high']})
            high=mem[0x846];skip=q['skip']
            assert value==q['expected'] and (q['high'] is None or high==q['high']),(match,index,value,q)
            assert mem[0x840:0x849]==struct.pack('<HHBBBBB',0x800+skip,0x811+skip,q['count'],q['bank'],high,q['actor'],q['first'])
            assert mem[0x7ff]==mem[0x822]==mem[0x83f]==mem[0x849]==165
            line_max=max(line_max,clocks);line_calls+=1;armed=False
        print('PASS AVR extended glyphs',match,'classes',len(keys),flush=True)
    for source in ('PunchOutNativeGlyphExtend.h','PunchOutNativeGlyphSelect.inc','PunchOutNativeGlyph.h','PlayableStorage.h'):
        bind(ROOT/'src'/source)
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/test_native_packet_raster.py',elf,binary,out/'uzebox.h'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,ship_eligible=False,runtime_integrated=False,compiler=compiler,
        profiles=14,all_class_ids_tested_per_image=len(keys),raw_select_calls=raw_calls,line_state_calls=line_calls,
        sampled_line_states=True,full_sample_match=a.full_match,epoch_faults=faults,real_kernel_SPI=True,
        real_sparse_mapper_and_extension_provider=True,completed_transfer_SPI_model=True,minimum_SPI_read_gap=min_gap,
        physical_stack_and_ABI_and_guards=True,maximum_component_stack_bytes=max_stack,
        maximum_select_clocks=select_max,maximum_line_state_clocks=line_max,linked_test_text_bytes=binary.stat().st_size,
        new_extension_static_SRAM_bytes=0,full_frontend_timing_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
