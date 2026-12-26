#!/usr/bin/env python3
"""Prototype persistent Mac-row patches from actual ROM tile-writer footprints.

Native player/referee poses share a nametable. A pose changes its written rows;
redrawing a whole canned composite discards the other actor's retained art.
This tool keeps every distinct observed context and rejects ambiguous patches.
"""
import argparse,hashlib,json
from pathlib import Path
from dataclasses import replace
from build_native_mac_catalog import unpack_functions,REGS
from build_spi_fight_assets import Renderer,extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--contexts',type=Path,nargs='+',required=True)
    p.add_argument('--output',type=Path,default=ROOT/'build/native-mac-patches');a=p.parse_args()
    rom=read_ines(ROOT/'assets/punchout.nes');base=extract_background(rom.prg);pal=read_fight_profiles(rom.prg)[0].masked
    functions=unpack_functions(ROOT/'build/triplet-mac-victory-fixed/mac_rows.inc');lookup={v:i for i,v in enumerate(functions)}
    patches={};conflicts=[];observations=[];max_width=max_stores=0;over_budget=[]
    for source in a.contexts:
        path=source if source.name.endswith('.json') else source/'contexts.json';data=json.loads(path.read_text())
        for context in data['contexts']:
            assert 'mac_writes' in context,'Recapture with tile-writer footprints'
            rows=sorted({((address-0x2000)//32)*8+i for address,v in context['mac_writes']
                if 0x2000<=address<0x23C0 for i in range(8) if 81<=((address-0x2000)//32)*8+i<224})
            if not rows:continue
            bg=replace(base,nametables=(path.parent/context['ppu_file']).read_bytes())
            pixels=Renderer(rom.chr_rom,bg).render(bytes([248])*256,5,context['bank'])[1]
            origin=min(rows);height=max(rows)-origin+1;chain=[]
            for y in range(origin,origin+height):
                used=[x for x in range(60,216) if pixels[y][x] and pal[pixels[y][x]]!=pal[0]]
                left=min(used) if used else 96;width=max(used)-left+1 if used else 0
                max_width=max(max_width,width);max_stores=max(max_stores,len(used))
                assert width<=64,(context['pose'],y,width,len(used))
                if len(used)>36:over_budget.append(dict(pose=context['pose'],row=y,stores=len(used)))
                sig=tuple(sorted(f' std Y+{x-left},r{REGS[rgb_to_uzebox332(NES_RGB[pal[pixels[y][x]]])]}' for x in used))
                if sig not in lookup:lookup[sig]=len(functions);functions.append(sig)
                chain.append((lookup[sig],left-24))
            patch=dict(origin=origin,height=height,rows=chain)
            key=str(context['pose'])
            if key not in patches:patches[key]=patch
            elif patches[key]!=patch:
                conflicts.append(dict(pose=context['pose'],update=context['update'],source=str(path),
                    different_rows=[origin+i for i,(old,new) in enumerate(zip(patches[key]['rows'],chain)) if old!=new]))
            observations.append(dict(source=str(path.resolve()),update=context['update'],pose=context['pose']))
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'patches.json').write_text(json.dumps(patches,indent=2)+'\n')
    (out/'functions.json').write_text(json.dumps(functions)+'\n')
    report=dict(prototype=True,runtime_integrated=False,full_pose_coverage=False,
        poses=len(patches),observations=len(observations),rows=len(functions),new_rows=len(functions)-1133,
        max_width=max_width,max_stores=max_stores,over_77_cycle_budget=over_budget,consistent_per_pose=not conflicts,conflicts=conflicts,
        original_rom_sha256=hashlib.sha256((ROOT/'assets/punchout.nes').read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
