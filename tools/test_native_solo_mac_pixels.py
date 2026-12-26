#!/usr/bin/env python3
"""Compare physical row placement and executed fonts with original PPU/OAM.

Uses the real body-buffer coordinates (display x=buffer x+8), allocated
source records and linked calibrated font instructions. This is a body-row
composition check, not an ISR/upper-screen/deadline or whole-bout proof.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import struct

from build_native_tile_storage import shadow_addresses
from capture_native_display import unpack,metadata
from extract_chr_graphics import read_ines
from extract_palette_profiles import NES_RGB,rgb_to_uzebox332
from native_port_palette import palette
from pack_native_packet_rows import restore
from pose_avr_test_cpu import load,run
from test_native_display_glyphs import fetch_trace,line_scroll

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=True,parents=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or expected==h,path
        assert bindings.get(str(path.resolve()),h)==h,path
        bindings[str(path.resolve())]=h;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for path,h in v['source_bindings'].items():bind(Path(path),h)
        return v
    previous=report(ROOT/'build/native-fight-rows-host-v70/validation.json')
    host=ROOT/'build/native-fight-rows-overlay-host-v71';current=report(host/'validation.json')
    font=ROOT/'build/native-solo-mac-font-v71';report(font/'validation.json')
    assert current['all_sampled_rows_resolved']
    requested=[dict(match=f['match'],profile=f['profile'],snapshot=f['snapshot'],y=f['y'],tired=f['tired'],was_missing=True)
        for f in previous['failures']]
    # Also compare every body row of the first sampled Sandman field, not
    # just the twenty newly supplied overlays.
    requested.extend(dict(match=11,profile='pressure',snapshot=0,y=y,tired=tired,was_missing=False)
        for y in range(80,224) for tired in (0,1))
    unique={}
    for row in requested:unique.setdefault((row['match'],row['profile'],row['snapshot'],row['y'],row['tired']),row)
    requested=list(unique.values())
    requested=sorted(requested,key=lambda r:(r['match'],r['profile'],r['snapshot'],r['y'],r['tired']))
    ptr=C.POINTER(C.c_ubyte)
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)
    lib=C.CDLL(str(host/'fight.so'));lib.start.argtypes=[ptr,C.c_ubyte,ptr];lib.start.restype=C.c_ubyte
    lib.produce.argtypes=[ptr,ptr,C.c_uint16,C.c_ubyte,ptr];lib.produce.restype=C.c_ubyte
    scalar_path=ROOT/'build/native-foreground-delta-sequence-avr-v68/reference.so';bind(scalar_path)
    scalar=C.CDLL(str(scalar_path));scalar.reference_init.argtypes=[ptr,C.c_ubyte];scalar.reference_init.restype=C.c_ubyte
    scalar.reference_frame.argtypes=[ptr,*([C.c_ubyte]*5),ptr];scalar.reference_frame.restype=C.c_ubyte
    program={}
    for path in (ROOT/'build/native-components-avr-v42/Playable.elf',ROOT/'build/native-extended-rows-v55/extension.elf',font/'solo.elf'):
        bind(path);part,_=load(path);program.update(part)
    rom_path=ROOT/'assets/punchout.nes';bind(rom_path);chr_rom=read_ines(rom_path).chr_rom
    positions=shadow_addresses();image=layout=packet=records=rgb=blue=snapshot=m=oam=trace=table=None;group=None
    failures=[];compared=font_calls=missing_compared=0;row_results=[]
    def expected_row(y,tired):
        scroll=line_scroll(m,oam,y);fine=scroll&7;band=y//8;pixels=[];opaque=[]
        for fetch in range(34):
            column=(32+(scroll>>3)+fetch)&63;nt=column>>5;col=column&31
            tile=snapshot[nt*1024+band*32+col];attr=snapshot[nt*1024+960+band//4*8+col//4]
            pal=(attr>>(((band&2)<<1)|(col&2)))&3
            at=(m['high_fe'] if trace[y][1][fetch] else 0)*4096+tile*16+(y&7)
            lo,hi=chr_rom[at],chr_rom[at+8]
            mac=nt==0 and ((11<=band<=26 and 3<=col<=7) or (band==27 and 1<=col<=8))
            for dx in range(8):
                bit=7-dx;value=(lo>>bit&1)|((hi>>bit&1)<<1)
                color=rgb_to_uzebox332(NES_RGB[snapshot[2304+(pal*4+value if value else 0)]&63])
                # Preserve the port's fixed Mac colors, as in the existing
                # font/graphics tests. Captured NES palettes can already be
                # tired, or share opponent flash colors; both test settings
                # here explicitly select normal/tired port Mac registers.
                if mac and value:color={1:114,2:134 if tired else 0,3:183}[value]
                pixels.append(color);opaque.append(bool(value))
        pixels=bytearray(pixels[8+fine:232+fine]);opaque=opaque[8+fine:232+fine]
        owned=set();colors=palette(matched)
        for i in range(3,64):
            sy,tile,attr,x=oam[i*4:i*4+4];top=sy+1
            if not top<=y<top+height or not 8<x<240:continue
            row=y-top
            if attr&128:row=height-1-row
            bank=m['high_fe'] if height==16 and tile&1 else m['low_fe']
            tile=(tile&254)+row//8 if height==16 else tile
            at=bank*4096+tile*16+(row&7);lo,hi=chr_rom[at],chr_rom[at+8]
            for dx in range(8):
                column=x+dx-8;bit=dx if attr&64 else 7-dx;value=(lo>>bit&1)|((hi>>bit&1)<<1)
                if not 0<=column<224 or not value or column in owned:continue
                owned.add(column)
                if not(attr&32 and opaque[column]):pixels[column]=colors[(attr&3)*4+value]
        return bytes(pixels)
    for c in requested:
        key=c['match'],c['profile'],c['snapshot']
        if key!=group:
            group=key;matched=c['match'];capture=ROOT/f'build/native-roster-display-v54/m{matched:02}-{c["profile"]}.snapshots.z';bind(capture)
            snapshot=unpack(capture)[c['snapshot']];m=metadata(snapshot);oam=snapshot[2048:2304];height=16 if m['control']&32 else 8
            trace=fetch_trace(snapshot[:2048],oam,m)
            image=bind(ROOT/f'build/native-foreground-cache-allocated-v67/fight-{matched:02}.bin')
            layout=json.loads(bind(ROOT/f'build/native-foreground-cache-allocated-v67/fight-{matched:02}.json'))
            packet=bytearray(layout['packed_records']['bytes'])
            for segment in layout['packed_records']['segments']:
                packet[segment['logical']:segment['logical']+segment['bytes']]=image[segment['address']:segment['address']+segment['bytes']]
            rgb=[bytearray(image[31744:32512]),bytearray(image[31744:32512])];blue=image[32816]
            patch=next(r for r in layout['regions'] if r['name']=='tired_palette_patch');at=patch['address']
            for i in range(struct.unpack_from('<H',image,at)[0]):
                slot=struct.unpack_from('<H',image,at+2+i*2)[0];assert rgb[1][slot]==0;rgb[1][slot]=134
            assert lib.start(array(image),matched,array(bytes(snapshot[at-8192] for at in positions)))
            legacy=bind(ROOT/f'build/native-foreground-allocated-v62/fight-{matched:02}.bin');assert scalar.reference_init(array(legacy),matched)
            table=(C.c_ubyte*432)();assert scalar.reference_frame(array(oam),height,m['low_fe'],m['high_fe'],matched,m['bottom_scroll'],table)
        y=c['y'];tired=c['tired'];fallback=struct.unpack_from('<HB',bytes(table),(y-80)*3)
        args=array(bytes((y,height,m['low_fe'],m['high_fe'],matched,m['bottom_scroll'],m['top_scroll'],tired)));wire=(C.c_ubyte*11)()
        assert lib.produce(array(oam),args,*fallback,wire)
        rid,aa,bb,x,ax,bx=struct.unpack('<IHHBBB',bytes(wire));record=restore(packet,rid)
        strip=bytes(rgb[tired][ch*256+code] for code in record[:21] for ch in range(3))+bytes((record[21]^blue,))
        mem=bytearray(65536);target=0x900;mem[target:target+224]=bytes((blue,))*224
        mem[target+x:target+x+64]=strip;mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x100:0x200]=bytes(range(256))
        regs={1:0,3:0,4:target&255,5:target>>8,16:134 if tired else 0,17:114,18:255,19:183,20:23,
            23:bx,24:bb&255,25:bb>>8,28:(target+ax)&255,29:(target+ax)>>8}
        _,cycles,_,_,_=run(program,aa*2,mem,0,0,0,0,registers=regs,hardware_stack=True,
            preserved_registers=tuple(i for i in range(32) if i not in (21,26,27,30,31)))
        assert cycles==77; font_calls+=1
        actual=bytes(mem[target:target+224]);expected=expected_row(y,tired)
        differences=[i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b]
        if differences:failures.append(dict(**c,differences=len(differences),first_x=differences[0]+8,
            source_x=x,actor_x=ax,source_id=rid,a=aa,b=bb,
            kind='tired_foreground_palette_alias' if tired and all(actual[i]==134 and expected[i]==0 for i in differences)
                else 'unrepresented_fixed_background_edge' if all(i+8<16 for i in differences) else 'unclassified',
            changes=[[i+8,actual[i],expected[i]] for i in differences]))
        compared+=1;missing_compared+=bool(c['was_missing'])
        row_results.append(dict(**c,matched=not differences))
    for path in (Path(__file__),ROOT/'tools/test_native_display_glyphs.py',ROOT/'tools/native_port_palette.py',
        ROOT/'tools/pack_native_packet_rows.py',ROOT/'tools/pose_avr_test_cpu.py',
        ROOT/'build/native-direct-isr-check-v56/hybrid/PlayableMode/videoMode.s'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=not failures,component_only=True,runtime_integrated=False,ship_eligible=False,
        original_PPU_and_all_sprite_priority_reference=True,Mac_colors_projected_to_existing_port=True,physical_body_buffer_coordinates=True,
        diagnostic_complete=True,all_remaining_mismatches_classified=all(c['kind']!='unclassified' for c in failures),
        rows=compared,previously_missing_rows=missing_compared,executed_font_calls=font_calls,
        font_clocks=77,pixel_mismatches=len(failures),failures=failures,cases=row_results,
        full_ISR_and_upper_screen_verified=False,field469_verified=False,whole_bout_pacing_verified=False,
        source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Composition pixels',compared,'rows;',len(failures),'mismatches;',failures[:3],flush=True)
    if failures:raise SystemExit(1)


if __name__=='__main__':main()
