#!/usr/bin/env python3
"""Measure retained-actor dependencies in executed native PPU row patches.

A tile writer can update only part of a row. This diagnostic deliberately
keeps the other actor's pixels, both nametables and the full visible width.
It reports ambiguous pose/context keys rather than substituting a drawing.
"""
import argparse,json,hashlib
from pathlib import Path
from dataclasses import replace
from build_spi_fight_assets import Renderer,extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--contexts',type=Path,nargs='+',required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    rom=read_ines(ROOT/'assets/punchout.nes');base=extract_background(rom.prg)
    pal=read_fight_profiles(rom.prg)[0].masked;colors=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in pal)
    seen={};conflicts=[];by_pose={};pose_conflicts=[];row_ids={};observations=[];wide=[];over=[]
    for source in a.contexts:
      path=source/'contexts.json' if source.is_dir() else source
      data=json.loads(path.read_text())
      for c in data['contexts']:
        rows=sorted({((address-0x2000)%1024//32)*8+i for address,v in c['mac_writes']
            if 0x2000<=address<0x2800 and (address-0x2000)%1024<960
            for i in range(8) if 81<=((address-0x2000)%1024//32)*8+i<224})
        if not rows:continue
        ppu=(path.parent/c['ppu_file']).read_bytes()
        assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
        px=Renderer(rom.chr_rom,replace(base,nametables=ppu)).render(bytes([248])*256,5,c['bank'])[1]
        sig=[]
        for y in rows:
            rgb=bytes(colors[v] for v in px[y][8:232]);used=[x+8 for x,v in enumerate(rgb) if v!=colors[0]]
            width=max(used)-min(used)+1 if used else 0;stores=len(used)
            if width>64:wide.append(dict(pose=c['pose'],row=y,width=width,stores=stores))
            if stores>36:over.append(dict(pose=c['pose'],row=y,stores=stores))
            row_ids.setdefault(rgb,len(row_ids));sig.append((y,row_ids[rgb]))
        sig=tuple(sig);key=(c['pose'],c['getup'],c['referee'],c['bank'])
        observation=dict(source=str(path.resolve()),update=c['update'],key=key)
        if key in seen and seen[key]!=sig:conflicts.append(observation)
        else:seen[key]=sig
        if c['pose'] in by_pose and by_pose[c['pose']]!=sig:pose_conflicts.append(observation)
        else:by_pose[c['pose']]=sig
        observations.append(observation)
    report=dict(diagnostic_only=True,runtime_integrated=False,observations=len(observations),
        poses=len(by_pose),context_keys=len(seen),unique_pixel_rows=len(row_ids),
        pose_only_conflicts=pose_conflicts,context_key_conflicts=conflicts,
        wide_rows=wide,over_36_store_rows=over,
        max_width=max((v['width'] for v in wide),default=64),
        max_stores=max((v['stores'] for v in over),default=36),
        original_rom_sha256=hashlib.sha256((ROOT/'assets/punchout.nes').read_bytes()).hexdigest())
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:len(v) if isinstance(v,list) else v for k,v in report.items()},indent=2))
if __name__=='__main__':main()
