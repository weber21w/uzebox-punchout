#!/usr/bin/env python3
"""Derive exact missing-Mac opacity cases from executed display captures.

Both original OAM evaluation and the C-produced canonical key independently
derive ownership. Behind-background sprites still claim pixels before later
sprites. Output describes Mac composition over an exact foreground source;
it does not assert that the legacy OP atlas supplies that source on every row.
"""
import argparse
from collections import Counter
import ctypes as C
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import zlib

from avr_tools import host_compiler
from capture_native_display import unpack,metadata
from extract_chr_graphics import read_ines
from native_row_inputs import foreground_key
from test_native_display_glyphs import line_scroll,BANDS

ROOT=Path(__file__).resolve().parents[1]


class Source(C.Structure):
    _fields_=[('oam',C.POINTER(C.c_ubyte)),*[(n,C.c_ubyte) for n in ('y','height','low','high','match','scroll')]]


def owners_oam(chr_rom,oam,y,height,low,high,left,width):
    owned={}
    for i in range(3,64):
        sy,tile,attr,x=oam[i*4:i*4+4];top=sy+1
        if not top<=y<top+height:continue
        row=y-top
        if attr&128:row=height-1-row
        bank=high if height==16 and tile&1 else low
        tile=(tile&254)+row//8 if height==16 else tile
        at=bank*4096+tile*16+(row&7);lo,hi=chr_rom[at],chr_rom[at+8]
        for dx in range(8):
            px=x+dx-16-left;bit=dx if attr&64 else 7-dx
            if 0<=px<width and px not in owned and ((lo>>bit&1)|((hi>>bit&1)<<1)):
                owned[px]=bool(attr&32)
    return owned


def owners_key(chr_rom,key,fine,width):
    owned={}
    for at in range(0,len(key),5):
        bank,tile,phase,attr,x=key[at:at+5];row=(phase+(-fine if attr&128 else fine))&7
        address=bank*4096+tile*16+row;lo,hi=chr_rom[address],chr_rom[address+8]
        for dx in range(8):
            px=x-7+dx;bit=dx if attr&64 else 7-dx
            if 0<=px<width and px not in owned and ((lo>>bit&1)|((hi>>bit&1)<<1)):
                owned[px]=bool(attr&32)
    return owned


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('captures','glyphs','templates','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    captured=json.loads(bind(a.captures/'validation.json'));assert captured['passed']
    glyphs=json.loads(bind(a.glyphs/'validation.json'));assert glyphs['passed'] and glyphs['missing_nonblank_classes']==0
    templates=json.loads(bind(a.templates/'validation.json'));assert templates['passed']
    for report in (captured,glyphs,templates):
        for path,digest in report['source_bindings'].items():bind(Path(path),digest)
    models={(r['class_id'],r['fine']):r for r in json.loads(bind(a.templates/'rows.json'))}
    queries=json.loads(zlib.decompress(bind(a.glyphs/'queries.json.z')));qmap={}
    for q in queries:
        k=(bytes.fromhex(q['shadow']),q['actor'],q['band'],q['scroll'],q['bank'])
        value=(q['expected'],q['first']);assert k not in qmap or qmap[k]==value
        qmap[k]=value
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;\n')
    sources=[ROOT/'src/PunchOutNativeRow.c',ROOT/'src/PunchOutNativeRowMask.c']
    library=out/'mask.so'
    subprocess.run([host_compiler(),'-O2','-shared','-fPIC','-I'+str(out),'-I'+str(ROOT/'src'),*map(str,sources),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));ptr=C.POINTER(C.c_ubyte)
    full=lib.PO_NativeRow_Foreground;full.argtypes=[C.POINTER(Source),ptr,C.c_uint16];full.restype=C.c_uint16
    mask=lib.PO_NativeRowMask_Key;mask.argtypes=[C.POINTER(Source),C.c_ubyte,C.c_ubyte,ptr,C.c_uint16];mask.restype=C.c_uint16
    oam_buffer=(C.c_ubyte*256)();buffer=(C.c_ubyte*307)();relevant=(C.c_ubyte*307)()
    from build_native_tile_storage import shadow_addresses
    positions=shadow_addresses();rom=read_ines(ROOT/'assets/punchout.nes');bind(ROOT/'assets/punchout.nes')
    records={};case_counts=[];maximum=0;overlap=ref_overlap=total=actual_queries=0
    for case in captured['cases']:
        snapshots=unpack(a.captures/case['snapshot_file']);weights=Counter(case['fields']);case_total=case_masked=0
        for index,s in enumerate(snapshots):
            ppu,oam=s[:2048],s[2048:2304];m=metadata(s);height=16 if m['control']&32 else 8
            shadow=bytes(ppu[at-0x2000] for at in positions);oam_buffer[:]=oam
            for y in range(88,224):
                scroll=line_scroll(m,oam,y);gid,first=qmap[shadow,0,y//8,scroll,m['high_fe']]
                if (gid,y&7) not in models:continue
                model=models[gid,y&7];origin=(9 if y//8==27 else 11)+first;width=model['width']
                left=((origin*8)&255)+176-scroll
                source=Source(oam_buffer,y,height,m['low_fe'],m['high_fe'],case['match'],scroll)
                n=full(C.byref(source),buffer,307);assert n!=65535
                want=foreground_key(oam,height,m['low_fe'],m['high_fe'],y)
                expected_full=bytes((case['match'],scroll))+want if want else b''
                assert bytes(buffer[:n])==expected_full
                relevant[:]=b'\xa5'*307;k=mask(C.byref(source),origin,width,relevant,307);assert k!=65535
                key=bytes(relevant[:k]);maximum=max(maximum,k);actual_queries+=1
                expected_key=bytearray()
                for at in range(2,len(expected_full),5):
                    bank,tile,phase,attr,x=expected_full[at:at+5];relative=x-16-left
                    if relative<width and relative+8>0:expected_key+=bytes((bank,tile,phase,attr&224,relative+7))
                assert key==expected_key and bytes(relevant[k:])==b'\xa5'*(307-k)
                independent=owners_oam(rom.chr_rom,oam,y,height,m['low_fe'],m['high_fe'],left,width)
                assert owners_key(rom.chr_rom,key,y&7,width)==independent
                covered={x for x,behind in independent.items() if not behind}
                points=[point for point in model['points'] if point[0] not in covered]
                removed=len(model['points'])-len(points)
                ref=0;ref_first=0
                if (1,y//8) in BANDS:ref,ref_first=qmap[shadow,1,y//8,scroll,m['high_fe']]
                identity=(case['match'],gid,y&7,key)
                value=dict(match=case['match'],class_id=gid,fine=y&7,key=key.hex(),width=width,
                    points=points,removed_points=removed,observations=0,with_referee=0)
                if identity not in records:records[identity]=value
                item=records[identity];assert item['points']==points
                item['observations']+=weights[index];item['with_referee']+=weights[index]*bool(ref)
                item.setdefault('first',dict(snapshot=index,profile=case['profile'],y=y,origin=origin,scroll=scroll,
                    ref=ref,ref_first=ref_first,full_foreground=expected_full.hex()))
                total+=weights[index];case_total+=weights[index]
                overlap+=weights[index]*bool(removed);case_masked+=weights[index]*bool(removed)
                ref_overlap+=weights[index]*bool(ref)
        case_counts.append(dict(match=case['match'],profile=case['profile'],new_Mac_rows=case_total,occluded_rows=case_masked))
        print('PASS original new-Mac composition',case_counts[-1],flush=True)
    (out/'cases.json').write_text(json.dumps(list(records.values()))+'\n');bind(out/'cases.json')
    for path in (*sources,ROOT/'src/PunchOutNativeRow.h',ROOT/'src/PunchOutNativeRowMask.h',Path(__file__),
        ROOT/'tools/native_row_inputs.py',library,out/'uzebox.h'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        original_displayed_OAM_inputs=True,port_all_sprite_opacity_rules=True,native_C_key_generation=True,
        source_display_fields=captured['fields'],actual_C_queries=actual_queries,weighted_new_Mac_rows=total,
        weighted_occluded_rows=overlap,weighted_rows_with_referee=ref_overlap,unique_semantic_cases=len(records),
        maximum_key_bytes=maximum,requires_exact_foreground_source=True,whole_fight_pixels_verified=False,
        cases=case_counts,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
