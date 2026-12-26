#!/usr/bin/env python3
"""Audit state-derived native row inputs against every captured ROM field.

Reconstructs nametables from the original entrance plus the 211-byte persistent
shadow. Separately checks the current row recipes' semantic pixels and measures
background-band keys. No frame/context index is a proposed runtime input.
"""
import argparse
from collections import defaultdict,Counter
from dataclasses import replace
import hashlib
import json
from pathlib import Path
from build_native_tile_storage import shadow_addresses
from collect_native_mac_spi_rows import CachedRenderer
from build_spi_fight_assets import extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
from native_port_palette import palette as port_palette
from native_fg_overdraw import covered_foreground
from probe_native_mac_overflow import enemy_colors

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--geometry',type=Path,required=True)
    p.add_argument('--captures',type=Path,nargs='+',required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    bindings={}
    def read(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    functions=json.loads(read(a.geometry/'functions.json'));recipes=json.loads(read(a.geometry/'recipes.json'))
    fragments=json.loads(read(a.geometry/'spi-rows.json'));context_rows=json.loads(read(a.geometry/'contexts.json'))
    rows_by_context={(r['source'],r['context_index']):r['rows'] for r in context_rows}
    rom=read_ines(ROOT/'assets/punchout.nes');read(ROOT/'assets/punchout.nes')
    base=extract_background(rom.prg);bg_colors=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in read_fight_profiles(rom.prg)[0].masked)
    blue=bg_colors[0];positions=shadow_addresses()
    keys={};key_values=defaultdict(set);row_values=defaultdict(set);semantic_rows={};band_rows={}
    observed=fields=rows=shadow_checks=0;recipe_failures=[];shadow_failures=[];other_ppu_changes=Counter();seen_fields=set()
    ordinary=special=0;reports=[]
    for folder in a.captures:
        folder=folder.resolve();capture_path=folder/'contexts.json';data=json.loads(read(capture_path));assert data['all_fields_captured']
        case_path=Path(data['source_case']);case=json.loads(read(case_path));entry=read(case_path.parent/case['entry_file']);height=entry[0x80]
        initial=read(folder/data['initial']['ppu_file']);palette=bytes(16)+port_palette(case['match'])
        # All actual viewport variants are retained, including idle/OAM changes.
        samples={(f['context_index'],f['display_scroll']) for f in data['fields']}
        fields+=len(data['fields']);source_rows=0
        for context_index,scroll in sorted(samples):
            c=data['contexts'][context_index];ppu=read(folder/c['ppu_file']);assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
            shadow=bytes(ppu[v-0x2000] for v in positions)
            reconstructed=bytearray(initial)
            for address,value in zip(positions,shadow):reconstructed[address-0x2000]=value
            other_ppu_changes.update(0x2000+i for i,(x,y) in enumerate(zip(ppu,reconstructed)) if x!=y)
            full_renderers=[CachedRenderer(rom.chr_rom,replace(base,nametables=ppu,scroll_x=s)) for s in (entry[0x13],scroll)]
            rebuilt_renderers=[CachedRenderer(rom.chr_rom,replace(base,nametables=bytes(reconstructed),scroll_x=s)) for s in (entry[0x13],scroll)]
            high=full_renderers[0].prime_high_latch(0);rebuilt_high=rebuilt_renderers[0].prime_high_latch(0)
            screen=[];fine=[]
            for y in range(224):
                which=int(y>c['oam'][0]+1)
                raw,high=full_renderers[which].background_line(y,high,c['bank'])
                rebuilt,rebuilt_high=rebuilt_renderers[which].background_line(y,rebuilt_high,c['bank'])
                if y>=80:
                    shadow_checks+=1
                    if (raw,high)!=(rebuilt,rebuilt_high) and len(shadow_failures)<20:
                        shadow_failures.append(dict(source=str(capture_path),update=c['update'],scroll=scroll,row=y))
                screen.append(raw);fine.append((entry[0x13],scroll)[which]&7)
            rr=rows_by_context[(str(capture_path),context_index)]
            # Physical band keys can be read directly from shadow without
            # rendering pixels or retaining the full original nametables.
            for band in range(10,28):
                indices=[i for i,address in enumerate(positions) if (address&1023)<960 and ((address&1023)>>5)==band]
                attrs=[i for i,address in enumerate(positions) if (address&1023)>=960]
                key=bytes([band,c['bank']])+bytes(shadow[i] for i in indices+attrs)
                keys.setdefault(key,len(keys));values=[]
                for y in range(max(81,band*8),min(224,band*8+8)):
                    rid=rr[y-81];r=recipes[rid] if rid is not None else None
                    if r is None:signature=((),(),False)
                    else:signature=(tuple(tuple(v) for v in r['entries']),tuple(r['spi'] or ()),bool(r['direct_ko']))
                    row_values[(key,y&7)].add(signature);values.append(signature)
                key_values[key].add(tuple(values))
            for y in range(80,224):
                raw=screen[y][fine[y]:];expected=bytearray(bg_colors[v] for v in raw[8:232])
                visible=enemy_colors(rom,c,height,y,palette,raw)
                for x,color in visible.items():expected[x-8]=color
                rid=rr[y-81] if y>=81 else None;r=recipes[rid] if rid is not None else None
                restored=bytearray([blue])*224;delta=176-scroll
                if r and r['spi']:
                    special+=1;fragment,x=r['spi'];token=fragments[fragment]['pixels']
                    if r.get('spi_follows_scroll'):x+=delta
                    colors=bytes(t-256 if t>=256 else blue if not t else (0,114,255,183,23)[t-1] for t in token)
                else:
                    ordinary+=1;x=max(24,min(min(visible,default=88),151))
                    occupied,x,_,_=covered_foreground(rom,c,height,y,palette,raw,bg_colors,visible,x,r,functions,scroll)
                    colors=bytearray([blue])*64
                    for at,value in occupied.items():colors[at-x]=value
                assert 0<=x-8 and x-8+64<=224
                restored[x-8:x-8+64]=colors
                if r:
                    for fid,left in r['entries']:
                        for dx,color,lookup in functions[fid]['points']:
                            at=left+dx+delta
                            if not 0<=at<224:
                                recipe_failures.append(dict(source=str(capture_path),update=c['update'],scroll=scroll,row=y,outside=at));continue
                            restored[at]=color
                    if r['direct_ko']:
                        mask=0x87 if y in (145,151) else 0x33
                        for bit in range(8):restored[200+bit]=114 if (mask>>bit)&1 else 0
                if restored!=expected:
                    different=[[x,a,b] for x,(a,b) in enumerate(zip(restored,expected)) if a!=b]
                    if len(recipe_failures)<50:recipe_failures.append(dict(source=str(capture_path),update=c['update'],scroll=scroll,row=y,recipe=rid,differences=different[:12]))
                rows+=1;source_rows+=1
            observed+=1
        reports.append(dict(source=str(capture_path),fields=len(data['fields']),distinct_context_scrolls=len(samples),rows=source_rows))
        print('Audited native row state',folder.name,len(samples),'contexts/viewports',flush=True)
    read(Path(__file__))
    for name,digest in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
    report=dict(passed=not shadow_failures and not recipe_failures,component_only=True,runtime_integrated=False,
        captured_fields=fields,unique_context_viewports=observed,semantic_rows_checked=rows,
        ordinary_rows=ordinary,special_rows=special,shadow_background_rows_checked=shadow_checks,
        exact_shadow_background=not shadow_failures,shadow_failures=shadow_failures,
        exact_existing_recipe_pixels=not recipe_failures,recipe_failures=recipe_failures,
        background_band_keys=len(keys),unambiguous_band_keys=sum(len(v)==1 for v in key_values.values()),
        ambiguous_band_keys=sum(len(v)>1 for v in key_values.values()),
        background_key_row_variants=sum(len(v) for v in row_values.values()),
        changed_nonshadow_ppu_addresses={hex(a):n for a,n in sorted(other_ppu_changes.items())},
        captures=reports,source_bindings=bindings)
    (out/'band-keys.json').write_text(json.dumps([dict(key=k.hex(),variants=len(key_values[k])) for k in keys])+'\n')
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_bindings','captures','changed_nonshadow_ppu_addresses')},indent=2))
    if not report['passed']:raise SystemExit(1)


if __name__=='__main__':main()
