#!/usr/bin/env python3
"""Check persistent PPU patches and sprite overlap on every captured field.

Uses original full-field PPU/OAM observations, including fields with no Mac
write. This deliberately reports graphics dependencies rather than silently
accepting the independent-channel approximation.
"""
import argparse,hashlib,json
from pathlib import Path
from dataclasses import replace
from build_spi_fight_assets import Renderer,extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
from probe_native_mac_overflow import cost,enemy_colors

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',type=Path,nargs='+',required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    rom=read_ines(ROOT/'assets/punchout.nes');base=extract_background(rom.prg);profiles=read_fight_profiles(rom.prg)
    colors=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in profiles[0].masked);blue=colors[0]
    cache={};reports=[];bindings={}
    def background(folder,c,scroll=176):
        ppu=(folder/c['ppu_file']).read_bytes();assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
        # Keep the whole PPU key: offscreen FD tiles establish mapper latch
        # state before the visible body, even when their pixels are cropped.
        key=(ppu,c['bank'],scroll)
        if key not in cache:
            renderer=Renderer(rom.chr_rom,replace(base,nametables=ppu,scroll_x=scroll))
            pixels=renderer.render(bytes([248])*256,5,c['bank'])[1]
            fine=scroll&7
            cache[key]=[(bytes(colors[v] for v in pixels[y][8+fine:232+fine]),
                pixels[y][fine:]) for y in range(81,224)]
        return cache[key]
    for folder in a.captures:
        folder=folder.resolve();path=folder/'contexts.json';data=json.loads(path.read_text());assert data['all_fields_captured']
        bindings[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
        case_path=Path(data['source_case']);case=json.loads(case_path.read_text())
        height=(case_path.parent/case['entry_file']).read_bytes()[0x80]
        enemy_palette=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in profiles[case['match']].masked)
        initial=background(folder,data['initial']);retained=[r[0] for r in initial]
        differences=[];normal=[];heavy=[];sprite_rows=0;fields=0;no_patch_overlap=0
        for field in data['fields']:
            assert 'mac_rows' in field,'Recapture with per-field tile-writer footprints'
            c=data['contexts'][field['context_index']];raw=background(folder,c)
            for y in field['mac_rows']:retained[y-81]=raw[y-81][0]
            bad=[i+81 for i,(old,current) in enumerate(zip(retained,raw)) if old!=current[0]]
            if bad and len(differences)<20:differences.append(dict(update=field['update'],rows=bad,bank=c['bank']))
            visible=background(folder,c,field['display_scroll'])
            for i,(rgb,tokens) in enumerate(visible):
                y=i+81;fg=enemy_colors(rom,c,height,y,enemy_palette,tokens)
                hits=[x for x,value in fg.items() if rgb[x-8]!=blue and rgb[x-8]!=value]
                if not hits:continue
                sprite_rows+=1
                if not field['patch_consumed']:no_patch_overlap+=1
                target=heavy if cost(raw[i][0],blue)>77 else normal
                if len(target)<30:target.append(dict(update=field['update'],pose=c['pose'],row=y,
                    patch_consumed=field['patch_consumed'],pixels=hits))
            fields+=1
        report=dict(capture=str(path),match=case['match'],fields=fields,
            persistent_background_exact=not differences,persistent_background_differences=differences,
            foreground_overlap_rows=sprite_rows,overlap_without_mac_patch=no_patch_overlap,
            normal_channel_overlap_examples=normal,heavy_channel_overlap_examples=heavy)
        reports.append(report);print(json.dumps({k:len(v) if isinstance(v,list) else v for k,v in report.items()}),flush=True)
    result=dict(component_only=True,runtime_integrated=False,source_bindings=bindings,
        original_rom_sha256=hashlib.sha256((ROOT/'assets/punchout.nes').read_bytes()).hexdigest(),
        background_patch_model_verified=all(r['persistent_background_exact'] for r in reports),
        fields=sum(r['fields'] for r in reports),reports=reports)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
