#!/usr/bin/env python3
"""Replace capture recipe selection with exact glyph/sprite-row input keys.

This first complete semantic dispatch manifest is not yet a compact allocated
SPI program. It retains all foreground-dependent exceptions and rejects key
aliases instead of choosing a pose/frame exemplar. Every captured field is
checked, including repeated fields. Pixel/raster execution is a separate gate.
"""
import argparse,ctypes as C,hashlib,json,struct,subprocess
from collections import defaultdict,Counter
from pathlib import Path
from avr_tools import host_compiler
from build_native_tile_storage import shadow_addresses
from test_native_glyph_state import WRAPPER,BANDS
from native_row_inputs import glyph_key,foreground_key,plan_key
from extract_chr_graphics import read_ines
from native_port_palette import palette as port_palette

ROOT=Path(__file__).resolve().parents[1]

class RowSource(C.Structure):
    _fields_=[('oam',C.POINTER(C.c_ubyte)),*[(name,C.c_ubyte) for name in ('y','height','low','high','match','scroll')]]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--geometry',type=Path,required=True);p.add_argument('--compiled',type=Path,required=True)
    p.add_argument('--catalog',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    functions=json.loads(bind(a.compiled/'functions.json'));recipes=json.loads(bind(a.compiled/'recipes.json'))
    fragments=json.loads(bind(a.geometry/'spi-rows.json'));contexts=json.loads(bind(a.geometry/'contexts.json'))
    catalog=bind(a.catalog/'glyphs.bin');assert len(catalog)==1928
    rom=read_ines(ROOT/'assets/punchout.nes');bind(ROOT/'assets/punchout.nes');bind(ROOT/'default/PUNCHOUT.UZE')
    palettes={};foreground_pixels={};result_cache={}
    blank_fid=next(i for i,f in enumerate(functions) if not f['points'])
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    (out/'wrapper.c').write_text(WRAPPER)
    sources=[ROOT/'src'/n for n in ('PunchOutNativeGlyph.c','PunchOutNativeGlyphBand.c','PunchOutNativeGlyphState.c','PunchOutNativeRow.c')]
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared','-I'+str(out),
        '-I'+str(ROOT/'src'),str(out/'wrapper.c'),*map(str,sources),'-o',str(out/'state.so')],check=True)
    lib=C.CDLL(str(out/'state.so'));call=lib.test_state;ptr=C.POINTER(C.c_ubyte)
    call.argtypes=[ptr,ptr,C.c_ubyte,C.c_ubyte,C.c_ubyte,C.c_ubyte,C.c_ubyte,ptr];call.restype=C.c_uint16
    shadow_buffer=(C.c_ubyte*211)();catalog_buffer=(C.c_ubyte*len(catalog)).from_buffer_copy(catalog);result=(C.c_ubyte*39)()
    row_key=lib.PO_NativeRow_Key;row_key.argtypes=[ptr,C.c_uint16,C.c_uint16,C.c_ubyte,C.c_ubyte,C.c_ubyte];row_key.restype=C.c_ubyte
    foreground=lib.PO_NativeRow_Foreground;foreground.argtypes=[C.POINTER(RowSource),ptr,C.c_uint16];foreground.restype=C.c_uint16
    key_buffer=(C.c_ubyte*7)();fg_buffer=(C.c_ubyte*307)();oam_buffer=(C.c_ubyte*256)()
    rows_by_source=defaultdict(dict)
    for c in contexts:rows_by_source[c['source']][c['context_index']]=c['rows']
    positions=shadow_addresses();plans={};plan_keys=[];plan_entries=[];groups=defaultdict(lambda:defaultdict(set));examples={}
    entries=[];fields=observations=classifications=0;aliases=[];modes=Counter();source_data={}
    def plan_id(recipe):
        key=plan_key(recipe,fragments,blank_fid)
        draws,spi,follows,ko=key
        if spi and all(v<256 for v in spi[1]) and not any(p[2] for fid,x in draws for p in functions[fid]['points']):
            # Pure background geometry follows Mac's horizontal displacement
            # even when the originating observation only used scroll176.
            key=(draws,(-1,spi[1],spi[2]),True,ko)
        if key not in plans:
            plans[key]=len(plans);plan_keys.append(key)
            plan_entries.append(dict(a_entry=recipe['a_entry'] if recipe else 'po_mac_row_0',
                b_entry=recipe['b_entry'] if recipe else None))
        return plans[key]
    def rendered(pid,fg,fine,delta=0):
        cache_key=(pid,fg,fine,delta)
        if cache_key in result_cache:return result_cache[cache_key]
        draws,spi,follows,ko=plan_keys[pid]
        pixel_key=(fg,fine)
        if pixel_key not in foreground_pixels:
            pixels=[0]*224;owned=set()
            if fg:
                match=fg[0];palette=palettes[match]
                for at in range(2,len(fg),5):
                    bank,tile,phase,attr,x=fg[at:at+5]
                    row=(phase+(-fine if attr&128 else fine))&7;address=bank*4096+tile*16+row
                    lo,hi=rom.chr_rom[address],rom.chr_rom[address+8]
                    for dx in range(8):
                        column=x+dx-16;bit=dx if attr&64 else 7-dx;value=(lo>>bit&1)|((hi>>bit&1)<<1)
                        if not 0<=column<224 or not value or column in owned:continue
                        owned.add(column);pixels[column]=256+palette[(attr&3)*4+value]
            foreground_pixels[pixel_key]=pixels
        canvas=[0]*224 if spi else list(foreground_pixels[pixel_key])
        if spi:
            tag,values,x=spi;x=x-8+(delta if follows else 0)
            for dx,v in enumerate(values):
                at=x+dx
                if not 0<=at<224:return None
                canvas[at]=v
        for fid,x in draws:
            for dx,color,lookup in functions[fid]['points']:
                at=x+dx+delta
                if not 0<=at<224:return None
                canvas[at]=256+color if lookup else (0,114,255,183,23).index(color)+1
        if ko:
            mask=0x87 if fine in (1,7) else 0x33
            for bit in range(8):canvas[200+bit]=2 if mask>>bit&1 else 1
        if spi is None:
            visible=[x for x,v in enumerate(canvas) if v>=256]
            if visible and max(16,max(visible)-63)>min(143,min(visible)):return None
        result=struct.pack('<224H',*canvas);result_cache[cache_key]=result;return result
    for source,rows_by_context in sorted(rows_by_source.items()):
        folder=Path(source).parent;data=json.loads(bind(Path(source)));assert data['all_fields_captured']
        case_path=Path(data['source_case']);case=json.loads(bind(case_path));entry=bind(case_path.parent/case['entry_file'])
        height=entry[0x80];assert height==8,'This frozen geometry currently covers the8px Joe/Kaiser corpora'
        palettes[case['match']]=port_palette(case['match'])
        source_data[source]=(data,height)
        # Geometry represents default176 pixel positions; actual viewports are
        # applied to the selected commands by the publisher, not keyed by frame.
        for index,scroll in sorted({(f['context_index'],f['display_scroll']) for f in data['fields']}):
            c=data['contexts'][index]
            oam_buffer[:]=c['oam'];row_source=RowSource(oam_buffer,80,height,c['low_fe'],c['bank'],case['match'],scroll)
            ppu=bind(folder/c['ppu_file']);assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
            shadow_buffer[:]=bytes(ppu[address-0x2000] for address in positions)
            glyphs={}
            for actor,band in BANDS:
                viewport=entry[0x13] if band==11 else scroll
                gid=call(shadow_buffer,catalog_buffer,actor,band,c['bank'],viewport,255,result)
                assert gid not in (65534,65535),(source,index,actor,band,gid)
                origin=(0 if band==24 else 128) if actor else 72 if band==27 else 88
                glyphs[actor,band]=(gid,result[2],origin+8*result[2] if gid else 0);classifications+=1
            for y in range(80,224):
                mac,mf,mx=glyphs.get((0,y//8),(0,0,0));ref,rf,rx=glyphs.get((1,y//8),(0,0,0))
                assert row_key(key_buffer,mac,ref,y,mf,rf)==7
                key=bytes(key_buffer);assert key==glyph_key(mac,ref,y&7,mx//8,rx//8)
                rid=rows_by_context[index][y-81] if y>=81 else None;r=recipes[rid] if rid is not None else None
                pid=plan_id(r);semantic=plan_keys[pid]
                foreground_dependent=semantic[1] is not None or any(functions[fid]['points'] and any(p[2] for p in functions[fid]['points']) for fid,x in semantic[0])
                raw=foreground_key(c['oam'],height,c['low_fe'],c['bank'],y)
                expected_fg=bytes((case['match'],scroll))+raw if raw else b''
                row_source.y=y;n=foreground(C.byref(row_source),fg_buffer,307);assert n!=65535
                fg=bytes(fg_buffer[:n]);assert fg==expected_fg
                groups[key][fg].add(pid)
                examples.setdefault((key,fg,pid),(source,index,y))
                entries.append((source,index,scroll,y,key,fg,pid,foreground_dependent))
                modes['foreground_dependent' if foreground_dependent else 'background_only']+=1
        fields+=len(data['fields']);observations+=len(data['fields'])*144
        print('Derived semantic row keys',folder.name,len(data['contexts']),'contexts',flush=True)
    canonical={};equivalent_alternatives=0
    for key,fgs in groups.items():
        candidates=set().union(*fgs.values())
        ordinary={pid for pid in candidates if plan_keys[pid][1] is None and
                  not any(p[2] for fid,x in plan_keys[pid][0] for p in functions[fid]['points'])}
        for fg,values in fgs.items():
            delta=176-fg[1] if fg else 0
            expected={rendered(pid,fg,key[4],delta) for pid in values}
            if len(expected)!=1 or None in expected:
                aliases.append(dict(glyph_key=key.hex(),foreground_key=fg.hex(),plans=sorted(values),
                    examples=[examples[key,fg,v] for v in sorted(values)]))
            eligible={pid for pid in ordinary|values if rendered(pid,fg,key[4],delta) in expected}
            chosen=min(eligible,key=lambda pid:(pid not in ordinary,
                sum(len(functions[fid]['points']) for fid,x in plan_keys[pid][0]),pid))
            canonical[key,fg]=chosen;equivalent_alternatives+=len(values)-1
    # A background-only plan can be used without comparing sprite data only
    # when all observed plans for that glyph key have the same pure-BG plan.
    # Foreground-dependent plans always retain exact row guards, even for a
    # glyph key observed with only one sprite-row variant.
    by_plan={v:k for k,v in plans.items()};dependent={pid for _,_,_,_,_,_,pid,d in entries if d}
    table=[];exact_keys=guard_bytes=0
    for key,fgs in sorted(groups.items()):
        values={canonical[key,fg] for fg in fgs}
        ordinary=values-dependent
        wildcard=min(ordinary,key=lambda pid:(-sum(canonical[key,fg]==pid for fg in fgs),pid)) if ordinary else None
        guards=[dict(key=fg.hex(),plan=canonical[key,fg]) for fg in sorted(fgs) if canonical[key,fg]!=wildcard]
        table.append(dict(key=key.hex(),default=wildcard,guards=guards))
        exact_keys+=len(guards);guard_bytes+=sum(len(bytes.fromhex(g['key'])) for g in guards)
    lookup={bytes.fromhex(g['key']):g for g in table};checks=0
    if not aliases:
        for source,(data,height) in source_data.items():
            indexed=defaultdict(list)
            for s,index,scroll,y,key,fg,pid,d in entries:
                if s==source:indexed[index,scroll].append((key,fg,pid))
            for f in data['fields']:
                for key,fg,expected in indexed[f['context_index'],f['display_scroll']]:
                    group=lookup[key];actual=next((g['plan'] for g in group['guards'] if bytes.fromhex(g['key'])==fg),group['default'])
                    delta=176-f['display_scroll']
                    assert rendered(actual,fg,key[4],delta)==rendered(expected,fg,key[4],delta),('Dispatch differs from frozen raster pixels',source,f['update'],actual,expected)
                    checks+=1
    exported=[]
    for pid in range(len(plans)):
        draws,spi,follows,ko=by_plan[pid]
        exported.append(dict(draws=draws,spi=None if spi is None else dict(match=spi[0],pixels=list(spi[1]),x=spi[2]),
            spi_follows_scroll=follows,direct_ko=ko,**plan_entries[pid]))
    (out/'groups.json').write_text(json.dumps(table)+'\n');(out/'plans.json').write_text(json.dumps(exported)+'\n')
    (out/'aliases.json').write_text(json.dumps(aliases,indent=2)+'\n')
    for path in (*sources,ROOT/'src/PunchOutNativeGlyph.h',ROOT/'src/PunchOutNativeRow.h',Path(__file__),ROOT/'tools/native_row_inputs.py',
        ROOT/'tools/test_native_glyph_state.py',ROOT/'tools/build_native_tile_storage.py',ROOT/'tools/native_port_palette.py',
        ROOT/'tools/extract_chr_graphics.py',ROOT/'tools/extract_palette_profiles.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=not aliases,component_only=True,runtime_integrated=False,ship_eligible=False,
        compact_SPI_program_supplied=False,allocated=False,source_context_ids_in_runtime_keys=False,
        exact_sprite_rows_no_hashes=True,captured_fields=fields,semantic_rows_checked=checks,
        expected_field_row_observations=observations,original_context_rows=len(entries),glyph_classifications=classifications,
        glyph_key_groups=len(groups),unique_semantic_plans=len(plans),foreground_dependent_plans=len(dependent),
        exact_foreground_guards=exact_keys,raw_foreground_guard_bytes=guard_bytes,
        native_C_foreground_key_calls=len(entries),native_C_glyph_key_calls=len(entries),
        wildcard_requires_validated_foreground_window_and_priority=True,
        background_wildcard_groups=sum(g['default'] is not None for g in table),plan_observations=dict(modes),
        conflicting_keys=len(aliases),aliases=aliases[:8],source_bindings=bindings)
    report['equivalent_alternative_plans']=equivalent_alternatives
    report['output_sha256']={name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in ('groups.json','plans.json','state.so')}
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='source_bindings'},indent=2))
    if aliases:raise SystemExit(1)


if __name__=='__main__':main()
