#!/usr/bin/env python3
"""Measure native actor rows using actual tile-writer ownership.

Separates Mac/get-up pixels from referee pixels before counting codebook
entries. The two-actor minimum includes the proposed trampoline and Y restore;
it is a feasibility diagnostic, not a final compiler or storage proof.
"""
import argparse,hashlib,json
from pathlib import Path
from dataclasses import replace
from build_spi_fight_assets import Renderer,extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
from build_native_mac_catalog import unpack_functions
from probe_native_mac_overflow import cost
from test_native_mac_composite_rows import program_for,REGS

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--captures',nargs='+',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    rom=read_ines(ROOT/'assets/punchout.nes');base=extract_background(rom.prg)
    colors=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in read_fight_profiles(rom.prg)[0].masked);blue=colors[0]
    legacy={v:i for i,v in enumerate(unpack_functions(ROOT/'build/triplet-mac-victory-fixed/mac_rows.inc'))}
    cache={};rows={};unique={};observations=0;composites={};heavy={};bindings={}
    def identify(points):
        left=min((x for x,c,_ in points),default=0)
        sig=tuple((x-left,c) for x,c,_ in points)
        if sig not in rows:
            strings=tuple(sorted(f' std Y+{x},r{REGS[c]}' for x,c in sig))
            rows[sig]=dict(id=len(rows),points=[[x,c,0] for x,c in sig],legacy_row=legacy.get(strings),
                width=max((x for x,c in sig),default=0)+1)
        return rows[sig]['id'],left
    for folder in a.captures:
        folder=folder.resolve();path=folder/'contexts.json';data=json.loads(path.read_text());bindings[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
        for c in data['contexts']:
            ppu=(folder/c['ppu_file']).read_bytes();owners=(folder/c['owners_file']).read_bytes()
            assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
            assert hashlib.sha256(owners).hexdigest()==c['owners_sha256']
            key=(ppu,c['bank'])
            if key not in cache:
                cache[key]=Renderer(rom.chr_rom,replace(base,nametables=ppu)).render(bytes([248])*256,5,c['bank'])[1]
            bg=cache[key]
            for y in range(81,224):
                actor=[[],[]];full=bytes(colors[v] for v in bg[y][8:232])
                for x,color in enumerate(full):
                    if color==blue:continue
                    column=base.nametable*32+base.scroll_x//8+(x+16)//8
                    tile=((column//32)&1)*1024+(y//8)*32+column%32
                    owner=owners[tile];assert owner in (0,1)
                    actor[owner].append((x,color,0))
                if not any(actor):continue
                ids=[identify(points) for points in actor];unique[(tuple(full),tuple(ids))]=1;observations+=1
                if all(actor):
                    masks=[]
                    for points in actor:
                        mask=bytearray([blue])*224
                        for x,color,_ in points:mask[x]=color
                        masks.append(mask)
                    minimum=sum(cost(mask,blue) for mask in masks)+11
                    signature=tuple(tuple(points) for points in actor)
                    composites.setdefault(signature,dict(source=str(path),update=c['update'],row=y,
                        minimum_clocks=minimum,pixels=[len(points) for points in actor],actors=ids))
                if cost(full,blue)>77:
                    heavy.setdefault(full,dict(source=str(path),update=c['update'],row=y,actors=ids,
                        pixels=[len(points) for points in actor]))
    catalog=list(rows.values());bad=[v for v in composites.values() if v['minimum_clocks']>77]
    result=dict(component_only=True,runtime_integrated=False,source_bindings=bindings,
        nonempty_row_observations=observations,unique_positioned_rows=len(unique),
        separate_functions=len(catalog),reused_legacy_functions=sum(v['legacy_row'] is not None for v in catalog),
        new_functions=sum(v['legacy_row'] is None for v in catalog),
        two_actor_rows=len(composites),two_actor_rows_over77=len(bad),
        maximum_two_actor_minimum=max((r['minimum_clocks'] for r in composites.values()),default=0),
        full_background_heavy_rows=len(heavy),two_actor_failures=bad,
        raw_opaque_stores=sum(len(v['points']) for v in catalog))
    (a.output/'functions.json').write_text(json.dumps(catalog)+'\n')
    (a.output/'two-actor-rows.json').write_text(json.dumps(list(composites.values()))+'\n')
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:len(v) if isinstance(v,list) else v for k,v in result.items() if k!='source_bindings'},indent=2))
if __name__=='__main__':main()
