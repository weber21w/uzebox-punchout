#!/usr/bin/env python3
"""Check real roster display captures through C sprite mapper/glyph dispatch.

The fast reference walks pattern addresses, not native prefix shortcuts.
Representative traces are compared with the independently verified complete
MMC2 renderer. Missing catalog keys are recorded rather than invented.
"""
import argparse
from collections import Counter
import ctypes as C
import hashlib
import json
from pathlib import Path
import subprocess
import zlib

from avr_tools import host_compiler
from build_native_glyph_catalog import normalize
from build_native_tile_storage import shadow_addresses
from capture_native_display import unpack, metadata
from extract_chr_graphics import read_ines
from native_mapper_reference import render
from test_native_glyph_state import WRAPPER, BANDS

ROOT=Path(__file__).resolve().parents[1]


def line_scroll(m,oam,y):
    split=oam[0]+2
    return m['top_scroll'] if y<split else ((m['top_scroll']&248)|(m['bottom_scroll']&7)
        if y==split else m['bottom_scroll'])


def fetch_trace(ppu,oam,m,sprite_check=None):
    """Pattern-address transitions for the full frame, including dummy slots."""
    height=16 if m['control']&32 else 8
    rows=[ppu[b*32:b*32+32]+ppu[1024+b*32:1024+b*32+32] for b in range(30)]
    low=high=1
    for i in range(2,34):
        tile=rows[0][(32+m['top_scroll']//8+i)&63]
        if tile in (253,254):high=tile-253
    # The comparison renderer uses an empty prerender secondary-OAM fixture.
    # Its offscreen history does not select any displayed glyph by frame ID.
    if height==16:high=1
    result=[]
    for y in range(240):
        before=low|(high<<1);count=0
        if y:
            for at in range(0,256,4):
                sy,tile,attr,_=oam[at:at+4];top=sy+1
                if not top<=y<top+height:continue
                row=y-top
                if attr&128:row=height-1-row
                address=((tile&1)*4096+(tile&254)*16+(row//8)*16+row%8+8
                    if height==16 else tile*16+row+8)
                if address==0xfd8:low=0
                elif address==0xfe8:low=1
                elif 0x1fd8<=address<=0x1fdf:high=0
                elif 0x1fe8<=address<=0x1fef:high=1
                count+=1
                if count==8:break
            if height==16 and count<8:high=1
            if sprite_check is not None:sprite_check(y,height,before,low|(high<<1))
        incoming=high;starts=[];coarse=line_scroll(m,oam,y)//8
        for i in range(34):
            starts.append(high);tile=rows[y//8][(32+coarse+i)&63]
            if tile in (253,254):high=tile-253
        result.append((incoming,tuple(starts),high))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',type=Path,required=True)
    p.add_argument('--catalog',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    capture=json.loads(bind(a.captures/'validation.json'));assert capture['passed']
    assert capture['original_ROM_executed'] and capture['display_boundary']==0xa644 and not capture['post_entry_repairs']
    for path,digest in capture['source_bindings'].items():bind(Path(path),digest)
    catalog=bind(a.catalog/'glyphs.bin');assert len(catalog)==1928
    ids={bytes.fromhex(key):i+1 for i,key in enumerate(json.loads(bind(a.catalog/'keys.json')))}
    for name in ('test_native_display_glyphs.py','native_mapper_reference.py','test_native_glyph_state.py',
        'build_native_glyph_catalog.py','build_native_tile_storage.py','avr_tools.py','extract_chr_graphics.py'):
        bind(ROOT/'tools'/name)
    rom=read_ines(ROOT/'assets/punchout.nes');bind(ROOT/'assets/punchout.nes')
    sources=[ROOT/'src'/name for name in ('PunchOutNativeGlyph.c','PunchOutNativeGlyphBand.c',
        'PunchOutNativeGlyphState.c','PunchOutNativeMapper.c')]
    for path in [*sources,ROOT/'src/PunchOutNativeGlyph.h',ROOT/'src/PunchOutNativeMapper.h']:bind(path)
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    wrapper=out/'wrapper.c';wrapper.write_text(WRAPPER)
    library=out/'display.so'
    # Export only test_state and a mapper wrapper; production symbols stay hidden.
    mapper_wrapper=out/'mapper.c';mapper_wrapper.write_text('''#include "PunchOutNativeMapper.h"
__attribute__((visibility("default"))) u8 test_sprite(const u8 *oam,u8 y,u8 height,u8 state){
 return PO_NativeMapper_Sprites(oam,y,height,state);
}
''')
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared','-fvisibility=hidden',
        '-I'+str(out),'-I'+str(ROOT/'src'),*map(str,sources),str(wrapper),str(mapper_wrapper),
        '-o',str(library)],check=True)
    lib=C.CDLL(str(library));ptr=C.POINTER(C.c_ubyte)
    call=lib.test_state;call.argtypes=[ptr,ptr,C.c_ubyte,C.c_ubyte,C.c_ubyte,C.c_ubyte,C.c_ubyte,ptr];call.restype=C.c_uint16
    sprite=lib.test_sprite;sprite.argtypes=[ptr,C.c_ubyte,C.c_ubyte,C.c_ubyte];sprite.restype=C.c_ubyte
    shadow_buffer=(C.c_ubyte*211)();catalog_buffer=(C.c_ubyte*len(catalog)).from_buffer_copy(catalog)
    oam_buffer=(C.c_ubyte*256)();result=(C.c_ubyte*39)();positions=shadow_addresses()
    cases=[];missing={};known=set();query_cache={};fixtures={};trace_checks=0;sprite_calls=0;queries=0
    height_counts=Counter();shortcut_differences=Counter()
    for case in capture['cases']:
        path=a.captures/case['snapshot_file'];bind(path,case['sha256']);snapshots=unpack(path)
        assert len(snapshots)==case['snapshots'];frequencies=Counter(case['fields'])
        observations=unknown=blank=checked=0;verified_modes=set()
        for index,snapshot in enumerate(snapshots):
            ppu,oam=snapshot[:2048],snapshot[2048:2304];m=metadata(snapshot);weight=frequencies[index]
            height=16 if m['control']&32 else 8;height_counts[height]+=weight
            assert m['top_coarse']==m['bottom_coarse']==1 and not m['vertical_scroll'] and not m['vertical_coarse']
            assert m['low_fd']==5 and m['high_fd']==0 and m['high_fe']<4
            assert m['mask']&24==24 and oam[0]==93 and oam[3]==252
            shadow=bytes(ppu[at-0x2000] for at in positions);shadow_buffer[:]=shadow;oam_buffer[:]=oam
            def compare_sprite(y,h,before,expected):
                nonlocal sprite_calls
                assert sprite(oam_buffer,y,h,before)==expected,(case['match'],index,y,'sprite transfer')
                sprite_calls+=1
            trace=fetch_trace(ppu,oam,m,compare_sprite)
            if height not in verified_modes:
                f=dict(ppu=ppu,oam=oam,palette=snapshot[2304:2336],height=height,low_fe=m['low_fe'],
                    high_fe=m['high_fe'],scroll=m['top_scroll'],bottom_scroll=m['bottom_scroll'],
                    split_after_row=oam[0]+2,mask=m['mask'])
                _,old=render(rom.chr_rom,f,prerender_dummy_override=True)
                assert trace==old['background_latches'],(case['match'],index,'Reference trace disagreement')
                verified_modes.add(height);trace_checks+=1
            for y in range(88,224):
                band=y//8;scroll=line_scroll(m,oam,y);coarse=scroll//8;incoming,starts,_=trace[y]
                for actor in (0,1):
                    if (actor,band) not in BANDS:continue
                    nt=int(bool(actor and band==24))
                    cols=list(range(24,32)) if nt else list(range(8,25)) if actor else list(range(1,9)) if band==27 else list(range(3,8))
                    tiles=bytes(ppu[nt*1024+band*32+x] for x in cols)
                    palettes=bytes((ppu[nt*1024+960+band//4*8+x//4]>>(((band&2)<<1)|(x&2)))&3 for x in cols)
                    start=(32 if nt else 64)+cols[0];skip=max(0,32+coarse-start);at=max(0,start-32-coarse)
                    key=b''
                    if at>=34 or skip>=len(cols):expected=0;count=0;first=len(cols);skip=0;high=None
                    else:
                        high=starts[at];key,first=normalize(actor,m['high_fe'],high,tiles[skip:],palettes[skip:]);first+=skip
                        expected=ids.get(key,65535) if key else 0;count=len(cols)-skip
                    cache_key=(shadow,actor,band,scroll,m['high_fe'],incoming)
                    if cache_key not in query_cache:
                        actual=call(shadow_buffer,catalog_buffer,actor,band,m['high_fe'],scroll,incoming,result)
                        assert actual==expected,(case['match'],index,y,actor,actual,expected)
                        assert bytes(result[1:5])==bytes((count,first,skip,17+skip)),(case['match'],index,y,'shape')
                        if high is not None:assert result[0]==high,(case['match'],index,y,actor,'latch')
                        assert bytes(result[5:22])==tiles+bytes([165])*(17-len(cols))
                        assert bytes(result[22:])==palettes+bytes([165])*(17-len(cols))
                        # This measures the unsafe entrance-mode shortcut;
                        # it is never substituted for the explicit result.
                        shortcut=call(shadow_buffer,catalog_buffer,actor,band,m['high_fe'],scroll,255,result)
                        # Cache only the deterministic C operation, never
                        # the independent PPU reference's expected result.
                        again=call(shadow_buffer,catalog_buffer,actor,band,m['high_fe'],scroll,incoming,result)
                        assert again==actual
                        query_cache[cache_key]=(actual,shortcut,bytes(result[:5]))
                        fixtures[cache_key]=dict(shadow=shadow.hex(),actor=actor,band=band,scroll=scroll,
                            bank=m['high_fe'],incoming_high=incoming,expected=expected,count=count,first=first,
                            skip=skip,high=high)
                        checked+=1
                    actual,shortcut,observed=query_cache[cache_key]
                    assert actual==expected and observed[1:]==bytes((count,first,skip,17+skip))
                    if high is not None:assert observed[0]==high
                    shortcut_differences[height]+=weight*(shortcut!=actual)
                    observations+=weight;queries+=weight
                    if expected==65535:
                        unknown+=weight
                        item=missing.setdefault(key.hex(),dict(observations=0,first=dict(match=case['match'],profile=case['profile'],
                            snapshot=index,y=y,actor=actor,bank=m['high_fe'],height=height)))
                        item['observations']+=weight
                    elif key:known.add(key.hex())
                    else:blank+=weight
        result_case=dict(match=case['match'],profile=case['profile'],fields=case['updates'],snapshots=len(snapshots),
            weighted_line_queries=observations,new_C_queries=checked,unknown_queries=unknown,blank_queries=blank)
        cases.append(result_case);print('PASS displayed glyphs',result_case,'missing classes',len(missing),flush=True)
    (out/'queries.json.z').write_bytes(zlib.compress(json.dumps(list(fixtures.values())).encode(),9));bind(out/'queries.json.z')
    (out/'missing-keys.json').write_text(json.dumps(missing,indent=2)+'\n');bind(out/'missing-keys.json')
    for path in (wrapper,mapper_wrapper,library,out/'uzebox.h'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,original_ROM_displayed_state=True,
        committed_hardware_height=True,first_dispatch_stage_only=True,display_fields=capture['fields'],
        weighted_line_classification_queries=queries,unique_C_queries=len(query_cache),native_sprite_transfers=sprite_calls,
        full_MMC2_renderer_trace_comparisons=trace_checks,known_nonblank_classes=len(known),
        missing_nonblank_classes=len(missing),all_observed_glyph_assets_represented=not missing,
        sprite_heights_by_field=dict(height_counts),implicit_shortcut_differences=dict(shortcut_differences),
        full_foreground_composition_verified=False,AVR_full_target_verified=False,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
