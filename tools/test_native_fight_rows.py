#!/usr/bin/env python3
"""Join live mapper/glyph/priority/predictor inputs on captured ROM displays.

Host integration and current 128K image reads. No AVR deadline, physical
publication or final raster fit is inferred from this test.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import host_compiler
from build_native_glyph_catalog import normalize
from build_native_tile_storage import shadow_addresses
from capture_native_display import unpack, metadata
from native_row_inputs import foreground_key
from test_native_display_glyphs import fetch_trace, line_scroll

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',type=Path,default=ROOT/'build/native-roster-display-v54')
    p.add_argument('--layouts',type=Path,default=ROOT/'build/native-foreground-cache-allocated-v67')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--fields-per-case',type=int,default=4)
    p.add_argument('--audit-coverage',action='store_true',
        help='Verify exact accepted rows and atomic unknown rejection; report unresolved coverage explicitly')
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert expected is None or expected==digest,path
        assert bindings.get(str(path.resolve()),digest)==digest,path
        bindings[str(path.resolve())]=digest;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for name,digest in v['source_bindings'].items():bind(Path(name),digest)
        return v
    captures=report(a.captures/'validation.json');allocation=report(a.layouts/'validation.json')
    assert captures['original_ROM_executed'] and not captures['post_entry_repairs']
    assert allocation['capacity']==131072 and allocation['profiles']==14
    sources=[ROOT/'src'/name for name in (
        'NativeFightRows.c','NativeMapperBackground.c','PunchOutNativeMapper.c',
        'PunchOutNativeGlyph.c','PunchOutNativeGlyphBand.c','PunchOutNativeGlyphState.c',
        'PunchOutNativeGlyphExtend.c','PlayableNativeGlyphExtend.c','PlayableStorage.c',
        'PunchOutNativeTiles.c','PunchOutNativeRow.c','PunchOutNativeRowStorage.c',
        'PunchOutNativeRowLookup.c','PunchOutNativeRowExtended.c','PunchOutNativeRowPredict.c',
        'NativePairCommands.c')]
    for path in sources:bind(path)
    for path in (ROOT/'src').glob('*.h'):bind(path)
    for path in (ROOT/'src').glob('PunchOutNativeGlyph*.inc'):bind(path)
    (out/'avr').mkdir(exist_ok=True)
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    (out/'spiram.h').write_text('#include <uzebox.h>\nu8 SpiRamReadU8(u8,u16);void SpiRamReadInto(u8,u16,void*,u16);void SpiRamWriteU8(u8,u16,u8);\n')
    (out/'avr/pgmspace.h').write_text('#pragma once\n#define PROGMEM\n#define pgm_read_byte(p) (*(const unsigned char*)(p))\n#define pgm_read_word(p) (*(const unsigned short*)(p))\n')
    shim=out/'host.c'
    shim.write_text('''#include <assert.h>
#include <string.h>
#include "NativeFightRows.h"
#include "NativeMapperBackground.h"
#include "PlayableStorage.h"
#include "PunchOutNativeDirectMetadata.h"
unsigned char image[131072];volatile u8 po_opponent,po_epoch,po_error;
static PO_NativeRowStorage reader;static u8 work[450];
u8 PO_NativeSourceCache_IsOpen(void){return 1;}
u8 PO_NativeSourceCache_Epoch(void){return po_epoch;}
u8 PO_NativeRowStorage_Epoch(void){return po_epoch;}
void scene_read(u32 at,void *to,u16 n){
 assert(n && at<131072UL && at+n<=131072UL && (u32)(u16)at+n<=65536UL);
 memcpy(to,image+at,n);
}
u8 PO_NativeRowStorage_ReadPhysical(u32 at,u8 *to,u8 n){scene_read(at,to,n);return 1;}
void SpiRamWriteU8(u8 b,u16 at,u8 v){(void)b;(void)at;(void)v;assert(0);}
__attribute__((visibility("default"))) u8 start(const u8 *data,u8 match,const u8 *shadow){
 memcpy(image,data,131072);memcpy(image+7962,shadow,211);po_opponent=match;po_epoch=77;po_error=0;
 memset(work,165,sizeof(work));PO_TableReset();
 return PO_NativeDirectMetadata_Init(&reader,work+401) && !po_error;
}
__attribute__((visibility("default"))) u8 bg(u8 band,u8 scroll){return PO_NativeMapper_BackgroundHigh(band,scroll);}
__attribute__((visibility("default"))) u8 line(const u8 *oam,u8 y,u8 height,u8 top,u8 bottom){
 return PO_NativeMapper_LineHigh(oam,y,height,top,bottom);
}
__attribute__((visibility("default"))) u8 produce(const u8 *oam,const u8 *args,u16 id,u8 x,u8 *out){
 PO_NativeRowSource source={oam,args[0],args[1],args[2],args[3],args[4],args[5]};
 u8 saved[256];memcpy(saved,oam,256);PO_NativeDirectRow row;
 u8 ok=PO_NativeFightRows_Build(&reader,&source,args[6],args[7],id,x,work+1,448,&row);
 assert(!memcmp(saved,oam,256) && work[0]==165 && work[449]==165 && !po_error);
 if(ok){out[0]=row.id;out[1]=row.id>>8;out[2]=row.id>>16;out[3]=row.id>>24;
  out[4]=row.a;out[5]=row.a>>8;out[6]=row.b;out[7]=row.b>>8;
  out[8]=row.x;out[9]=row.ax;out[10]=row.bx;}
 return ok;
}
__attribute__((visibility("default"))) void debug(u8 *key,u8 *error){memcpy(key,work+342,7);*error=reader.error;}
__attribute__((visibility("default"))) u8 resolve(const u8 *key,const u8 *fg,u16 n,u8 *out){
 PO_NativeRowSelection selected;PO_NativeRowProgram value={0};
 if(!PO_NativeRowExtended_Find(&reader,key,fg,n,&selected))return 0;
 if(!(selected.flags&PO_ROW_SELECTION_BLANK) && !PO_NativeRowPredict_DecodeStorage(&reader,
   selected.address,selected.bytes,selected.count,selected.index,&value))return 0;
 out[0]=value.normal;out[1]=value.normal>>8;out[2]=value.normal>>16;out[3]=value.normal>>24;
 out[4]=value.tired;out[5]=value.tired>>8;out[6]=value.tired>>16;out[7]=value.tired>>24;
 out[8]=value.a;out[9]=value.a>>8;out[10]=value.b;out[11]=value.b>>8;
 out[12]=value.ax;out[13]=value.bx;out[14]=value.sx;out[15]=value.flags;return !reader.error;
}
''')
    flags=['-DPO_NATIVE_TILE_STORAGE=1','-DPO_NATIVE_ROW_STORAGE=1','-DPO_T3_CROWD_SLOT_BYTES=704',
           '-DPO_ROM_MAC_MOTION=1','-DPO_SHARED_SCENE_READ=1','-I'+str(out),'-I'+str(ROOT/'src')]
    library=out/'fight.so'
    subprocess.run([host_compiler(),'-std=c99','-O2','-shared','-fPIC','-fvisibility=hidden',
        '-ffunction-sections','-fdata-sections','-Wl,--gc-sections',*flags,*map(str,sources),str(shim),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));ptr=C.POINTER(C.c_ubyte)
    lib.start.argtypes=[ptr,C.c_ubyte,ptr];lib.start.restype=C.c_ubyte
    lib.bg.argtypes=[C.c_ubyte,C.c_ubyte];lib.bg.restype=C.c_ubyte
    lib.line.argtypes=[ptr,*([C.c_ubyte]*4)];lib.line.restype=C.c_ubyte
    lib.produce.argtypes=[ptr,ptr,C.c_uint16,C.c_ubyte,ptr];lib.produce.restype=C.c_ubyte
    lib.resolve.argtypes=[ptr,ptr,C.c_uint16,ptr];lib.resolve.restype=C.c_ubyte
    lib.debug.argtypes=[ptr,ptr]
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)
    # Original FG62 scalar is independent of the new mapper/glyph coordinator.
    scalar_folder=ROOT/'build/native-foreground-delta-sequence-avr-v68';report(scalar_folder/'validation.json')
    scalar=C.CDLL(str(scalar_folder/'reference.so'));bind(scalar_folder/'reference.so')
    scalar.reference_init.argtypes=[ptr,C.c_ubyte];scalar.reference_init.restype=C.c_ubyte
    scalar.reference_frame.argtypes=[ptr,*([C.c_ubyte]*5),ptr];scalar.reference_frame.restype=C.c_ubyte
    positions=shadow_addresses();shadow_set={at-8192 for at in positions}
    def fixed(band,column):
        return 254 if band>=12 else 253 if 22<=column<54 else 0
    glyphs=ROOT/'build/native-glyph-extended-allocated-v54';report(glyphs/'validation.json')
    # Exact semantic keys are reconstructed independently from full PPU data.
    keys=json.loads(bind(glyphs/'keys.json'))
    ids={bytes.fromhex(k):i+1 for i,k in enumerate(keys)}
    def actor(snapshot,m,y,who,trace):
        band=y//8
        if (who==0 and not 11<=band<=27) or (who==1 and band!=24 and not 17<=band<=22):return 0,0
        ppu=snapshot[:2048];scroll=line_scroll(m,snapshot[2048:2304],y);coarse=scroll//8
        nt=int(who==1 and band==24)
        columns=list(range(24,32)) if nt else list(range(8,25)) if who else list(range(1,9)) if band==27 else list(range(3,8))
        start=(32 if nt else 64)+columns[0];skip=max(0,32+coarse-start);at=max(0,start-32-coarse)
        if at>=34 or skip>=len(columns):return 0,len(columns)
        tiles=bytes(ppu[nt*1024+band*32+x] for x in columns)
        palettes=bytes((ppu[nt*1024+960+band//4*8+x//4]>>(((band&2)<<1)|(x&2)))&3 for x in columns)
        key,first=normalize(who,m['high_fe'],trace[y][1][at],tiles[skip:],palettes[skip:])
        return ids.get(key,65535) if key else 0,first+skip
    def expected_row(raw,key,scroll,tired,fallback):
        normal,tired_id,aa,bb,ax,bx,sx,flags=struct.unpack('<IIHHBBBB',raw)
        rid,x=fallback;origin=key[5] if key[0] or key[1] else key[6]
        if flags&1:
            x=(origin*8+sx)&255
            if flags&16:x+=176-scroll
            assert 24<=x<=151
            rid=tired_id if tired else normal;x-=8
        a_pc,b_pc=blank,blank;a_x=b_x=88
        if flags&2:a_pc=aa;a_x=((origin*8+ax)&255)+176-scroll
        if flags&4:b_pc=bb;b_x=((origin*8+bx)&255)+176-scroll
        return struct.pack('<IHHBBB',rid,a_pc,b_pc,x,a_x,b_x)
    results=[];failures=[];fixtures=[];rows=mapper_checks=static_cells=snapshots_checked=0;rng=random.Random(0x4697001)
    for case in captures['cases']:
        match=case['match'];snaps=unpack(a.captures/case['snapshot_file']);bind(a.captures/case['snapshot_file'],case['sha256'])
        image=bind(a.layouts/f'fight-{match:02}.bin');layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        legacy=bind(ROOT/f'build/native-foreground-allocated-v62/fight-{match:02}.bin')
        assert scalar.reference_init(array(legacy),match)
        # The fixed-trigger rule is checked on EVERY distinct captured PPU,
        # including fields not selected for the more expensive row join.
        for snap in snaps:
            for at,tile in enumerate(snap[:2048]):
                if at%1024>=960 or at in shadow_set:continue
                want=fixed(at%1024//32,(at//1024)*32+at%32)
                assert (tile if tile in (253,254) else 0)==want,(match,at,tile,want)
                static_cells+=1
            snapshots_checked+=1
        selected=sorted({0,len(snaps)-1,*[rng.randrange(len(snaps)) for _ in range(max(0,a.fields_per_case-2))]})
        image_buffer=array(image);field_results=[]
        for index in selected:
            snap=snaps[index];m=metadata(snap);oam=snap[2048:2304];height=16 if m['control']&32 else 8
            assert m['top_coarse']==m['bottom_coarse']==1 and not m['vertical_scroll'] and not m['vertical_coarse']
            shadow=array(bytes(snap[at-8192] for at in positions));oam_buffer=array(oam)
            assert lib.start(image_buffer,match,shadow)
            # The stream's calibrated blank PC is read by the real initializer.
            stream=b''.join(image[s['address']:s['address']+s['bytes']] for s in layout['native_row_lookup']['segments'])
            blank=struct.unpack_from('<H',stream,16)[0]
            trace=fetch_trace(snap[:2048],oam,m)
            table=(C.c_ubyte*432)();assert scalar.reference_frame(oam_buffer,height,m['low_fe'],m['high_fe'],match,m['bottom_scroll'],table)
            missed=0
            for y in range(80,224):
                assert lib.line(oam_buffer,y,height,m['top_scroll'],m['bottom_scroll'])==trace[y][0],(match,index,y,'line latch')
                assert lib.bg(y//8,line_scroll(m,oam,y))==trace[y][2],(match,index,y,'background latch')
                mapper_checks+=2
                mac,mfirst=actor(snap,m,y,0,trace);ref,rfirst=actor(snap,m,y,1,trace)
                assert mac!=65535 and ref!=65535
                mo=(9 if y//8==27 else 11)+mfirst if mac else 0
                ro=(0 if y//8==24 else 16)+rfirst if ref else 0
                key=struct.pack('<HHBBB',mac,ref,y&7,mo,ro)
                scroll=line_scroll(m,oam,y);fg=foreground_key(oam,height,m['low_fe'],m['high_fe'],y)
                fg=bytes((match,scroll))+fg if fg else b''
                fallback=struct.unpack_from('<HB',bytes(table),(y-80)*3)
                raw=(C.c_ubyte*16)();represented=not(mac or ref) or bool(lib.resolve(array(key),array(fg),len(fg),raw))
                for tired in (0,1):
                    args=array(bytes((y,height,m['low_fe'],m['high_fe'],match,m['bottom_scroll'],m['top_scroll'],tired)))
                    output=array(b'\xa5'*11);ok=lib.produce(oam_buffer,args,*fallback,output)
                    debug=(C.c_ubyte*7)();error=C.c_ubyte();lib.debug(debug,C.byref(error))
                    if not ok:
                        assert bytes(output)==b'\xa5'*11
                        assert not represented and bytes(debug)==key and not error.value,(match,index,y,'unexpected rejection')
                        failures.append(dict(match=match,profile=case['profile'],snapshot=index,y=y,tired=tired,
                            independent_key=key.hex(),producer_key=bytes(debug).hex(),foreground=fg.hex(),
                            independent_lookup_represented=represented,reader_error=error.value));missed+=1
                    else:
                        assert represented,(match,index,y,'producer accepted unknown')
                        assert bytes(debug)==key and bytes(output)==expected_row(bytes(raw),key,scroll,tired,fallback),(match,index,y,'row bytes')
                        rows+=1
                    if index==selected[0] and (y in (88,94,95,96,136,176,216,223) or (match==11 and case['profile']=='pressure')):
                        fixtures.append(dict(match=match,profile=case['profile'],snapshot_file=case['snapshot_file'],
                            snapshot=index,y=y,height=height,low_fe=m['low_fe'],high_fe=m['high_fe'],
                            bottom=m['bottom_scroll'],top=m['top_scroll'],tired=tired,
                            fallback_id=fallback[0],fallback_x=fallback[1],
                            output=bytes(output).hex() if ok else None,key=key.hex()))
            field_results.append(dict(snapshot=index,height=height,rows=288-missed,unresolved=missed))
        results.append(dict(match=match,profile=case['profile'],fields=field_results))
        print('PASS mapper/static; joined rows',match,case['profile'],sum(v['rows'] for v in field_results),'unresolved',sum(v['unresolved'] for v in field_results),flush=True)
    (out/'fixtures.json').write_text(json.dumps(fixtures,indent=2)+'\n');bind(out/'fixtures.json')
    for path in (Path(__file__),ROOT/'tools/test_native_display_glyphs.py',ROOT/'tools/native_row_inputs.py',
                 ROOT/'tools/build_native_glyph_catalog.py',ROOT/'tools/build_native_tile_storage.py',
                 ROOT/'tools/capture_native_display.py',shim,library,out/'uzebox.h',out/'spiram.h',out/'avr/pgmspace.h'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=not failures or a.audit_coverage,coverage_audit=a.audit_coverage,
        all_sampled_rows_resolved=not failures,component_only=True,runtime_integrated=False,ship_eligible=False,
        host_joined_mapper_glyph_priority_lookup=True,real_current_128K_images=True,
        original_ROM_captured_inputs=True,fresh_ROM_execution=False,profiles=14,
        selected_fields=sum(len(c['fields']) for c in results),rows=rows,unresolved_rows=len(failures),
        original_static_trigger_cells_verified=static_cells,distinct_PPU_snapshots_checked=snapshots_checked,
        independent_line_latch_checks=mapper_checks,workspace_bytes=348,metadata_cache_bytes=16,
        new_static_SRAM_in_producer=0,new_SPI_allocation_bytes=0,
        final_composited_fight_pixels_verified=False,AVR_deadline_verified=False,field469_verified=False,
        whole_bout_pacing_verified=False,failures=failures,cases=results,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Joined live row result:',rows,'accepted,',len(failures),'unresolved; mapper checks',mapper_checks,flush=True)
    if failures and not a.audit_coverage:raise SystemExit(1)


if __name__=='__main__':main()
