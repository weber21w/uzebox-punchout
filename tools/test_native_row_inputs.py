#!/usr/bin/env python3
"""Execute native row-input packing, including flip/phase and atomic guards.

Exact keys are compared to the host selector's keys; decoded keys are also
checked against the original port-style sprite pixel/priority oracle. These
are input preparation components, not a live compositor or a field budget.
"""
import argparse,ctypes as C,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import host_compiler,tool
from native_row_inputs import foreground_key,glyph_key
from extract_chr_graphics import read_ines
from probe_native_mac_overflow import enemy_colors
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]


class Source(C.Structure):
    _fields_=[('oam',C.POINTER(C.c_ubyte)),*[(name,C.c_ubyte) for name in ('y','height','low','high','match','scroll')]]


def decoded(key,fine,chr_rom,palette,background):
    pixels={};owned=set()
    for at in range(2,len(key),5):
        bank,tile,phase,attr,x=key[at:at+5];row=(phase+(-fine if attr&128 else fine))&7
        start=bank*4096+tile*16+row;lo,hi=chr_rom[start],chr_rom[start+8]
        for dx in range(8):
            position=x+dx-8;bit=dx if attr&64 else 7-dx;value=(lo>>bit&1)|((hi>>bit&1)<<1)
            if not 8<=position<232 or not value or position in owned:continue
            owned.add(position)
            if not(attr&32 and background[position]&3):pixels[position]=palette[16+(attr&3)*4+value]
    return pixels


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--captures',type=Path,nargs='+',required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    source=ROOT/'src/PunchOutNativeRow.c';header=ROOT/'src/PunchOutNativeRow.h'
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared','-I'+str(out),'-I'+str(ROOT/'src'),str(source),'-o',str(out/'inputs.so')],check=True)
    lib=C.CDLL(str(out/'inputs.so'));ptr=C.POINTER(C.c_ubyte)
    foreground=lib.PO_NativeRow_Foreground;foreground.argtypes=[C.POINTER(Source),ptr,C.c_uint16];foreground.restype=C.c_uint16
    glyph=lib.PO_NativeRow_Key;glyph.argtypes=[ptr,C.c_uint16,C.c_uint16,C.c_ubyte,C.c_ubyte,C.c_ubyte];glyph.restype=C.c_ubyte
    oam_buffer=(C.c_ubyte*256)();output=(C.c_ubyte*320)();destination=C.cast(C.byref(output,1),ptr)
    original=bytes([165])*320;rom=read_ines(ROOT/'assets/punchout.nes');bind(ROOT/'assets/punchout.nes')
    snapshots=set();fields=0
    for folder in a.captures:
        data=json.loads(bind(folder/'contexts.json'));cp=Path(data['source_case']);case=json.loads(bind(cp));entry=bind(cp.parent/case['entry_file']);height=entry[0x80]
        fields+=len(data['fields']);snapshots.update((height,c['low_fe'],c['bank'],case['match'],bytes(c['oam'])) for c in data['contexts'])
    rng=random.Random(0xA0_F6_42);palette=rng.randbytes(32);host_cases=pixel_cases=invalid=0;queries=[];maximum_length=0;forms=set()
    def check(oam,y,height,low,high,match,scroll,collect=False):
        nonlocal host_cases,pixel_cases,maximum_length
        oam_buffer[:]=oam;output[:]=original;s=Source(oam_buffer,y,height,low,high,match,scroll)
        raw=foreground_key(oam,height,low,high,y);expected=bytes((match,scroll))+raw if raw else b''
        result=foreground(C.byref(s),destination,307)
        assert result==len(expected) and bytes(output)==b'\xa5'+expected+original[1+len(expected):]
        assert bytes(oam_buffer)==oam
        background=rng.randbytes(240);context=dict(oam=oam,bank=high,low_fe=low)
        assert decoded(expected,y&7,rom.chr_rom,palette,background)==enemy_colors(rom,context,height,y,palette,background)
        host_cases+=1;pixel_cases+=1;maximum_length=max(maximum_length,result)
        if collect:
            queries.append((oam,y,height,low,high,match,scroll,307,expected))
            if expected:queries.append((oam,y,height,low,high,match,scroll,len(expected)-1,None))
        return result
    for height,low,high,match,oam in sorted(snapshots):
        for y in range(80,224):
            n=check(oam,y,height,low,high,match,176)
            form=(height,n)
            if form not in forms:
                forms.add(form);check(oam,y,height,low,high,match,163,True)
    captured_maximum_length=maximum_length;captured_avr_queries=len(queries)
    for i in range(8192):
        oam=bytearray(rng.randbytes(256));y=rng.randrange(80,224);height=8 if i&1 else 16
        for index in range(3,64):
            if rng.randrange(3)==0:oam[index*4]=max(0,y-rng.randrange(height+1))
        check(bytes(oam),y,height,rng.randrange(32),rng.randrange(32),rng.randrange(14),rng.randrange(256),i<256)
    # All61 contributing rows: the two-byte header makes the maximum307.
    dense=bytes((100,253,255,100))*64;assert check(dense,101,16,31,3,13,255,True)==307
    for y,height,low,high,match in ((79,8,1,1,0),(224,8,1,1,0),(100,0,1,1,0),(100,9,1,1,0),(100,16,32,1,0),(100,8,1,32,0),(100,8,1,1,14)):
        output[:]=original;s=Source(oam_buffer,y,height,low,high,match,176)
        assert foreground(C.byref(s),destination,307)==65535 and bytes(output)==original;invalid+=1
    assert foreground(None,destination,307)==65535;invalid+=1
    glyph_queries=[]
    for y in range(80,224):
        band=y//8
        for mac,ref in ((0,0),(1,0),(512,0),(0,1),(0,512),(214,214)):
            mf=rng.randrange(8 if band==27 else 5);rf=rng.randrange(8 if band==24 else 17)
            valid=(not mac or band>=11) and (not ref or 17<=band<=22 or band==24)
            mo=(9 if band==27 else 11)+mf if mac else 0;ro=(0 if band==24 else 16)+rf if ref else 0
            expected=glyph_key(mac,ref,y&7,mo,ro) if valid else None
            glyph_queries.append((mac,ref,y,mf,rf,expected))
    glyph_queries.extend((mac,ref,y,mf,rf,None) for mac,ref,y,mf,rf in ((513,0,100,0,0),(0,513,150,0,0),(1,0,100,5,0),(0,1,150,0,17),(0,1,192,0,8),(0,0,224,0,0)))
    for mac,ref,y,mf,rf,expected in glyph_queries:
        output[:]=original;result=glyph(destination,mac,ref,y,mf,rf)
        assert result==(7 if expected is not None else 0)
        assert bytes(output)==(b'\xa5'+expected+original[8:] if expected is not None else original)
    elf=out/'inputs.elf';subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-nostdlib',
        '-I'+str(out),'-I'+str(ROOT/'src'),'-Wl,--gc-sections,--relax,-u,PO_NativeRow_Key,-u,PO_NativeRow_Foreground,-e,PO_NativeRow_Key',
        str(source),'-lc','-lgcc','-o',str(elf)],check=True)
    binary=out/'inputs.bin';subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');mem=bytearray(65536);mem[0x5d]=255;mem[0x5e]=16
    clocks_max=captured_clocks_max=key_clocks=avr_cases=0
    for qi,(oam,y,height,low,high,match,scroll,capacity,expected) in enumerate(queries):
        mem[0x800:0x900]=oam;record=struct.pack('<H6B',0x800,y,height,low,high,match,scroll);mem[0x700:0x708]=record
        mem[0xaff:0xc3f]=original
        final={}
        value,clocks,_,writes,reads=run(program,symbols['PO_NativeRow_Foreground'],mem,0,0,0,0,
            registers={24:0,25:7,22:0,23:11,20:capacity&255,21:capacity>>8},registers_out=final,flash=flash,hardware_stack=True)
        value=final[24]|(final[25]<<8)
        assert value==(65535 if expected is None else len(expected)),(qi,y,height,capacity,value,None if expected is None else len(expected))
        assert mem[0xaff:0xc3f]==(original if expected is None else b'\xa5'+expected+original[1+len(expected):])
        assert mem[0x800:0x900]==oam and mem[0x700:0x708]==record
        assert all(0x20<=at<0x60 or 0x1000<=at<0x1100 or 0xb00<=at<0xc33 for at in writes)
        clocks_max=max(clocks_max,clocks);avr_cases+=1
        if qi<captured_avr_queries:captured_clocks_max=max(captured_clocks_max,clocks)
    for mac,ref,y,mf,rf,expected in glyph_queries:
        mem[0xaff:0xc3f]=original
        value,clocks,_,writes,reads=run(program,symbols['PO_NativeRow_Key'],mem,0,0,0,0,
            registers={24:0,25:11,22:mac&255,23:mac>>8,20:ref&255,21:ref>>8,18:y,16:mf,14:rf},flash=flash,hardware_stack=True)
        assert value&255==(7 if expected is not None else 0)
        assert mem[0xaff:0xc3f]==(b'\xa5'+expected+original[8:] if expected is not None else original)
        assert all(0x20<=at<0x60 or 0x1000<=at<0x1100 or 0xb00<=at<0xb07 for at in writes)
        key_clocks=max(key_clocks,clocks);avr_cases+=1
    for path in (Path(__file__),source,header,ROOT/'tools/native_row_inputs.py',ROOT/'tools/probe_native_mac_overflow.py',
        ROOT/'tools/build_spi_fight_assets.py',ROOT/'tools/extract_chr_graphics.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        original_oam_snapshots=len(snapshots),captured_fields=fields,host_foreground_keys=host_cases,
        exact_sprite_pixel_priority_comparisons=pixel_cases,seed=0xA0F642,synthetic_oam_cases=8192,
        host_glyph_keys=len(glyph_queries),invalid_inputs_rejected=invalid,maximum_key_bytes=maximum_length,
        maximum_captured_foreground_key_bytes=captured_maximum_length,
        avr_cases=avr_cases,physical_avr_stack=True,atomic_capacity_failure=True,new_static_sram_bytes=0,
        maximum_foreground_key_clocks=clocks_max,maximum_glyph_key_clocks=key_clocks,
        maximum_captured_foreground_key_clocks=captured_clocks_max,
        spi_cost_included=False,whole_bout_pacing_verified=False,linked_text_bytes=binary.stat().st_size,
        elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest(),source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_bindings'},indent=2))


if __name__=='__main__':main()
