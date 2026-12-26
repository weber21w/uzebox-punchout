#!/usr/bin/env python3
"""Check live glyph dispatch against the independently verified MMC2 model.

Uses every captured context/viewport, original OAM sprite selection/dummy
fetches, and the ROM sprite-zero viewport schedule. Unknown catalog keys are
reported explicitly; this is classification verification, not complete assets
or final row composition. Neither context IDs nor frames reach the C code.
"""
import argparse,ctypes as C,hashlib,json,subprocess
from pathlib import Path
from avr_tools import host_compiler
from build_native_tile_storage import shadow_addresses
from build_native_glyph_catalog import normalize
from test_native_glyph_state import WRAPPER,BANDS
from native_mapper_reference import render
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',type=Path,nargs='+',required=True)
    p.add_argument('--catalog',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    catalog=bind(a.catalog/'glyphs.bin');assert len(catalog)==1928
    ids={bytes.fromhex(k):i+1 for i,k in enumerate(json.loads(bind(a.catalog/'keys.json')))}
    rom=read_ines(ROOT/'assets/punchout.nes');bind(ROOT/'assets/punchout.nes');profiles=read_fight_profiles(rom.prg)
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    (out/'wrapper.c').write_text(WRAPPER);sources=[ROOT/'src'/n for n in ('PunchOutNativeGlyph.c','PunchOutNativeGlyphBand.c','PunchOutNativeGlyphState.c')]
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared','-fvisibility=hidden','-I'+str(out),
        '-I'+str(ROOT/'src'),str(out/'wrapper.c'),*map(str,sources),'-o',str(out/'state.so')],check=True)
    lib=C.CDLL(str(out/'state.so'));call=lib.test_state;ptr=C.POINTER(C.c_ubyte)
    call.argtypes=[ptr,ptr,C.c_ubyte,C.c_ubyte,C.c_ubyte,C.c_ubyte,C.c_ubyte,ptr];call.restype=C.c_uint16
    shadow_buffer=(C.c_ubyte*211)();data_buffer=(C.c_ubyte*len(catalog)).from_buffer_copy(catalog);result=(C.c_ubyte*39)()
    positions=shadow_addresses();queries={};unknown_keys={};fields=contexts=cases=unknown=blank=0;heights=set();known_keys=set()
    for folder in a.captures:
        data=json.loads(bind(folder/'contexts.json'));assert data['all_fields_captured'];fields+=len(data['fields'])
        cp=Path(data['source_case']);case=json.loads(bind(cp));entry=bind(cp.parent/case['entry_file']);height=entry[0x80]
        assert height in (8,16);heights.add(height)
        for index,lower in sorted({(f['context_index'],f['display_scroll']) for f in data['fields']}):
            c=data['contexts'][index];assert c['oam'][0]==93 and c['oam'][3]==252
            ppu=bind(folder/c['ppu_file']);assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
            shadow=bytes(ppu[address-0x2000] for address in positions);shadow_buffer[:]=shadow
            f=dict(ppu=ppu,oam=bytes(c['oam']),palette=bytes(profiles[case['match']].masked),height=height,
                low_fe=c['low_fe'],high_fe=c['bank'],scroll=entry[0x13],bottom_scroll=lower,split_after_row=95,mask=30)
            _,trace=render(rom.chr_rom,f,prerender_dummy_override=True)
            for y in range(88,224):
                band=y//8
                scroll=entry[0x13] if y<95 else (entry[0x13]&248)|(lower&7) if y==95 else lower
                coarse=scroll//8;incoming,starts,_=trace['background_latches'][y]
                for actor in (0,1):
                    if (actor,band) not in BANDS:continue
                    nt=int(bool(actor and band==24))
                    cols=list(range(24,32)) if nt else list(range(8,25)) if actor else list(range(1,9)) if band==27 else list(range(3,8))
                    tiles=bytes(ppu[nt*1024+band*32+x] for x in cols)
                    palettes=bytes((ppu[nt*1024+960+band//4*8+x//4]>>(((band&2)<<1)|(x&2)))&3 for x in cols)
                    start=(32 if nt else 64)+cols[0];skip=max(0,32+coarse-start);at=max(0,start-32-coarse)
                    actual=call(shadow_buffer,data_buffer,actor,band,c['bank'],scroll,incoming,result)
                    if at>=34 or skip>=len(cols):
                        high=None;expected=0;count=0;first=len(cols);skip=0;blank+=1
                    else:
                        high=starts[at];assert result[0]==high,('latch',index,y,actor,bytes(result[:5]),high)
                        key,first=normalize(actor,c['bank'],high,tiles[skip:],palettes[skip:]);first+=skip
                        expected=ids.get(key,65535) if key else 0;count=len(cols)-skip
                        if expected==65535:
                            unknown+=1;unknown_keys.setdefault(key.hex(),dict(context=index,y=y,actor=actor,band=band,bank=c['bank']))
                        elif key:known_keys.add(key.hex())
                        else:blank+=1
                    assert actual==expected and bytes(result[1:5])==bytes((count,first,skip,17+skip)),('dispatch',index,y,actor,actual,expected,bytes(result[:5]))
                    assert bytes(result[5:22])==tiles+bytes([165])*(17-len(cols)) and bytes(result[22:])==palettes+bytes([165])*(17-len(cols))
                    q=dict(actor=actor,band=band,scroll=scroll,bank=c['bank'],shadow=shadow.hex(),expected=expected,
                        high=high,count=count,first=first,skip=skip,incoming_high=incoming)
                    key=(actor,band,coarse,c['bank'],tiles,palettes,incoming,expected,first)
                    queries.setdefault(key,q);cases+=1
            contexts+=1
            if contexts%128==0:print('PASS mapper-derived glyph viewports',contexts,'queries',cases,'unknown classes',len(unknown_keys),flush=True)
    (out/'queries.json').write_text(json.dumps(list(queries.values()))+'\n');bind(out/'queries.json')
    (out/'missing-keys.json').write_text(json.dumps(unknown_keys,indent=2)+'\n');bind(out/'missing-keys.json')
    for path in (*sources,ROOT/'src/PunchOutNativeGlyph.h',Path(__file__),ROOT/'tools/test_native_glyph_state.py',
        ROOT/'tools/native_mapper_reference.py',ROOT/'tools/build_native_glyph_catalog.py',ROOT/'tools/build_native_tile_storage.py',
        ROOT/'tools/extract_chr_graphics.py',ROOT/'tools/extract_palette_profiles.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,first_dispatch_stage_only=True,
        source_kind='original_OAM_and_full_MMC2_fetch_history',sprite_heights_verified=sorted(heights),
        high_table_sprite_fetches_verified=16 in heights,actual_viewport_pairs=contexts,captured_fields=fields,
        exact_line_classification_queries=cases,known_nonblank_classes=len(known_keys),blank_queries=blank,
        unknown_queries=unknown,missing_nonblank_classes=len(unknown_keys),all_observed_assets_represented=not unknown_keys,
        avr_query_cases=len(queries),source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='source_bindings'},indent=2))


if __name__=='__main__':main()
