#!/usr/bin/env python3
"""Check state-derived glyph latches against complete nametable fetch histories.

The reference traverses the original PPU fetch order, including prerender, all
fine rows, scroll split, FD/FE changes and partially unfetched left strips.
No context/frame identifier reaches C. This is not a final raster frontend.
"""
import argparse,ctypes as C,hashlib,json,random,subprocess
from pathlib import Path
from avr_tools import host_compiler
from build_native_tile_storage import shadow_addresses
from build_native_glyph_catalog import normalize

ROOT=Path(__file__).resolve().parents[1]
BANDS=[(0,b) for b in range(11,28)]+[(1,b) for b in range(17,23)]+[(1,24)]
WRAPPER=r'''
#include "PunchOutNativeGlyph.h"
#include <string.h>
static const u8 *shadow,*catalog;
static u8 error;
u8 PO_NativeGlyph_Read(u16 at){if(at>=1928){error=1;return 0;}return catalog[at];}
void PO_NativeGlyph_ShadowRead(u8 at,u8 *to,u8 n){
    if((u16)at+n>211){error=1;return;}memcpy(to,shadow+at,n);
}
__attribute__((visibility("default")))
u16 test_state(const u8 *source,const u8 *data,u8 actor,u8 band,u8 bank,u8 scroll,u8 incoming,u8 *out){
    u8 storage[36];memset(storage,165,sizeof(storage));shadow=source;catalog=data;error=0;
    PO_NativeGlyph g={0,0,42,bank,255,actor,37};
    u16 result=incoming!=255?PO_NativeGlyph_LineState(&g,band,scroll,storage+1,incoming):PO_NativeGlyph_State(&g,band,scroll,storage+1);
    if(error || storage[0]!=165 || storage[35]!=165 || g.bank!=bank || g.actor!=actor)return 65534;
    out[0]=g.high;out[1]=g.count;out[2]=g.first;
    out[3]=g.tiles?g.tiles-(storage+1):255;out[4]=g.palettes?g.palettes-(storage+1):255;
    memcpy(out+5,storage+1,34);return result;
}
'''


def fetch_inputs(ppu,top_scroll,scroll,split,incoming=None):
    """Full original nametable fetch traversal; no native-prefix shortcuts."""
    physical=[ppu[b*32:b*32+32]+ppu[1024+b*32:1024+b*32+32] for b in range(28)]
    high=0;coarse=top_scroll//8
    for i in range(2,34):
        tile=physical[0][(32+coarse+i)&63]
        if tile in (253,254):high=tile-253
    starts={};observations=0
    for y in range(224):
        if incoming is not None:high=incoming
        band=y//8;coarse=(top_scroll if y<=split else scroll)//8;row=physical[band]
        targets={}
        for actor,b in ((0,band),(1,band)):
            if (actor,b) not in BANDS:continue
            starts.setdefault((actor,band,coarse),set())
            position=(1 if band==27 else 3)+64 if not actor else 56 if band==24 else 72
            # The NT1 row24 strip can begin left of this line's first fetch.
            if actor and band==24:position=max(position,32+coarse)
            index=position-(32+coarse)
            if 0<=index<34:targets[index]=actor
        for i in range(34):
            if i in targets:starts[targets[i],band,coarse].add(high);observations+=i in targets
            tile=row[(32+coarse+i)&63]
            if tile in (253,254):high=tile-253
    return starts,observations


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',type=Path,nargs='+',required=True)
    p.add_argument('--catalog',type=Path,required=True);p.add_argument('--prefixes',type=Path,required=True)
    p.add_argument('--line-latches',action='store_true',help='Check arbitrary post-sprite high-latch inputs, including16px effects')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def read(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    catalog=read(a.catalog/'glyphs.bin');assert len(catalog)==1928
    keys=json.loads(read(a.catalog/'keys.json'));ids={bytes.fromhex(k):i+1 for i,k in enumerate(keys)}
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    wrapper=out/'wrapper.c';wrapper.write_text(WRAPPER);library=out/'state.so'
    sources=[ROOT/'src'/n for n in ('PunchOutNativeGlyph.c','PunchOutNativeGlyphBand.c','PunchOutNativeGlyphState.c')]
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared','-fvisibility=hidden',
        '-I'+str(out),'-I'+str(ROOT/'src'),str(wrapper),*map(str,sources),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));run=lib.test_state;ptr=C.POINTER(C.c_ubyte)
    run.argtypes=[ptr,ptr,C.c_ubyte,C.c_ubyte,C.c_ubyte,C.c_ubyte,C.c_ubyte,ptr];run.restype=C.c_uint16
    shadow_buffer=(C.c_ubyte*211)();data_buffer=(C.c_ubyte*len(catalog)).from_buffer_copy(catalog);result=(C.c_ubyte*39)()
    positions=shadow_addresses();cases=fields=observations=partial=unfetched=unknown=line_cases=0;queries={}
    def compare(ppu,top_scroll,scroll,split,bank,collect=True,line_high=None):
        nonlocal cases,observations,partial,unfetched,unknown,line_cases
        shadow=bytes(ppu[address-0x2000] for address in positions);shadow_buffer[:]=shadow
        starts,n=fetch_inputs(ppu,top_scroll,scroll,split,line_high);observations+=n
        # The sprite-zero split is inside band11. Query each actual viewport
        # independently; the frontend must retain that fine-row split too.
        for (actor,band,coarse),high in starts.items():
            view_scroll=scroll if coarse==scroll//8 else top_scroll
            nt=1 if actor and band==24 else 0
            cols=list(range(24,32)) if nt else list(range(8,25)) if actor else list(range(1,9)) if band==27 else list(range(3,8))
            tiles=bytes(ppu[nt*1024+band*32+x] for x in cols)
            palettes=bytes((ppu[nt*1024+960+band//4*8+x//4]>>(((band&2)<<1)|(x&2)))&3 for x in cols)
            actual=run(shadow_buffer,data_buffer,actor,band,bank,view_scroll,255 if line_high is None else line_high,result)
            assert len(high)<=1,(actor,band,view_scroll,high)
            skip=max(0,coarse-24) if nt else 0
            if not high:
                expected=0;first=len(cols);count=0;incoming=None;unfetched+=1
            else:
                incoming=next(iter(high));assert result[0]==incoming,(actor,band,view_scroll,incoming,bytes(result[:5]))
                key,first=normalize(actor,bank,incoming,tiles[skip:],palettes[skip:]);first+=skip
                expected=ids.get(key,65535) if key else 0;count=len(cols)-skip;partial+=bool(skip)
            assert actual==expected and bytes(result[1:5])==bytes((count,first,skip,17+skip)),(actor,band,view_scroll,actual,expected,bytes(result[:5]))
            assert bytes(result[5:22])==tiles+bytes([165])*(17-len(cols)) and bytes(result[22:])==palettes+bytes([165])*(17-len(cols))
            cases+=1;unknown+=actual==65535
            line_cases+=line_high is not None
            if collect:
                key=(actor,band,coarse,bank,tiles,palettes,incoming,expected,first,line_high)
                queries.setdefault(key,dict(actor=actor,band=band,scroll=view_scroll,bank=bank,shadow=shadow.hex(),
                    expected=expected,high=incoming,count=count,first=first,skip=skip,incoming_high=line_high))
    initials=[]
    for match in range(14):
        initial=read(a.prefixes/f'initial-{match:02}.ppu');initials.append(initial);compare(initial,176,176,93,1)
    contexts=0
    for folder in a.captures:
        data=json.loads(read(folder/'contexts.json'));assert data['all_fields_captured'];fields+=len(data['fields'])
        case_path=Path(data['source_case']);case=json.loads(read(case_path));entry=read(case_path.parent/case['entry_file'])
        assert entry[0x80]==8,'The State shortcut corpus must use8x8 sprites; test16px with explicit line-latch inputs'
        for index,scroll in sorted({(f['context_index'],f['display_scroll']) for f in data['fields']}):
            context=data['contexts'][index];ppu=read(folder/context['ppu_file']);assert hashlib.sha256(ppu).hexdigest()==context['ppu_sha256']
            compare(ppu,entry[0x13],scroll,context['oam'][0]+1,context['bank']);contexts+=1
        print('PASS state-derived glyphs',folder.name,flush=True)
    rng=random.Random(0xFD_FE_40);fuzz=2048
    for i in range(fuzz):
        ppu=bytearray(rng.choice(initials));shadow=bytes(rng.choice((253,254,255,rng.randrange(256))) for _ in positions)
        for address,value in zip(positions,shadow):ppu[address-0x2000]=value
        bank=rng.randrange(4)
        compare(ppu,176,i%256,93,bank,collect=i<64)
        if a.line_latches:
            for high in (0,1):compare(ppu,176,i%256,93,bank,collect=i<32,line_high=high)
    invalid=0
    for actor in (0,1,2,255):
        for band in range(256):
            for bank in (1,4,255):
                if bank==1 and (actor,band) in BANDS:continue
                actual=run(shadow_buffer,data_buffer,actor,band,bank,176,255,result)
                assert actual==65535 and bytes(result[:5])==bytes((255,42,37,255,255)) and bytes(result[5:])==bytes([165])*34
                invalid+=1
    if a.line_latches:
        for high in (2,3,254):
            for actor,band in BANDS:
                actual=run(shadow_buffer,data_buffer,actor,band,1,176,high,result)
                assert actual==65535 and bytes(result[:5])==bytes((255,42,37,255,255)) and bytes(result[5:])==bytes([165])*34
                invalid+=1
    query_file=out/'queries.json';query_file.write_text(json.dumps(list(queries.values()))+'\n');read(query_file)
    for path in (*sources,ROOT/'src/PunchOutNativeGlyph.h',Path(__file__),ROOT/'tools/build_native_glyph_catalog.py',ROOT/'tools/build_native_tile_storage.py'):read(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        source_kind='full_original_PPU_fetch_history',first_dispatch_stage_only=True,
        sprite_mode_verified=8,high_table_sprite_fetches_verified=False,
        arbitrary_post_sprite_line_latches_checked=a.line_latches,
        explicit_line_latch_queries=line_cases,
        captured_fields=fields,context_viewports=contexts,original_entrances=14,seed=0xFD_FE_40,
        arbitrary_shadow_cases=fuzz,scroll_values_tested=256,exact_state_queries=cases,
        latch_fetch_observations=observations,partially_unfetched_left_strips=partial,
        entirely_unfetched_strips=unfetched,unknown_strips_rejected=unknown,
        invalid_actor_band_bank_cases=invalid,
        avr_query_cases=len(queries),source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='source_bindings'},indent=2))


if __name__=='__main__':main()
