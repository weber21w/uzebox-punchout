#!/usr/bin/env python3
"""Build observed native row recipes for independent Mac/referee drawing.

Ordinary rows keep the existing opponent SPI channel. Heavy rows use an exact
SPI/computed split. Two-actor rows use a 77-clock trampoline when its minimum
fits; dense exceptions retain a single composite entry. No cartridge is built.
"""
import argparse,hashlib,json
from pathlib import Path
from dataclasses import replace
from build_spi_fight_assets import Renderer,extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
from build_native_mac_catalog import unpack_functions
from probe_native_mac_overflow import enemy_colors
from test_native_mac_composite_rows import program_for,REGS

ROOT=Path(__file__).resolve().parents[1]

def minimum(points):
    if not points:return 4
    left=min(x for x,c,l in points);chunks={};loads=0
    for x,c,lookup in points:
        offset=x-left;chunk=0 if offset<=63 else 1+(offset-64)//63
        if lookup:chunks.setdefault(chunk,set()).add(c)
    shifts=max((max(x for x,c,l in points)-left-1)//63,0)
    return 4+2*len(points)+4*shifts+2*sum(map(len,chunks.values()))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--captures',nargs='+',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--direct-ko-strip',action='store_true')
    p.add_argument('--contain-foreground',action='store_true',help='Keep every visible opponent pixel in its 64-pixel SPI window')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    rom=read_ines(ROOT/'assets/punchout.nes');base=extract_background(rom.prg);profiles=read_fight_profiles(rom.prg)
    colors=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in profiles[0].masked);blue=colors[0]
    legacy={v:i for i,v in enumerate(unpack_functions(ROOT/'build/triplet-mac-victory-fixed/mac_rows.inc'))}
    bg_cache={};solved={};functions=[];lookup={};fragments={};failures=[];bindings={};observations=0;mode_counts={};context_rows=[]
    def add_function(points):
        left,ops,clocks=program_for(points)
        key=tuple(ops)
        if key not in lookup:
            simple=tuple(sorted(f' std Y+{x-left},r{REGS[c]}' for x,c,l in points)) if all(not l for x,c,l in points) else None
            lookup[key]=len(functions);functions.append(dict(points=[[x-left,c,l] for x,c,l in points],ops=ops,
                minimum_clocks=clocks,legacy_row=legacy.get(simple) if simple is not None else None))
        return lookup[key],left
    for folder in a.captures:
        folder=folder.resolve();path=folder/'contexts.json';data=json.loads(path.read_text());bindings[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
        case_path=Path(data['source_case']);case=json.loads(case_path.read_text());match=case['match']
        height=(case_path.parent/case['entry_file']).read_bytes()[0x80]
        palette=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in profiles[match].masked)
        for context_index,c in enumerate(data['contexts']):
            row_bindings=[]
            ppu=(folder/c['ppu_file']).read_bytes();owners=(folder/c['owners_file']).read_bytes()
            assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
            assert hashlib.sha256(owners).hexdigest()==c['owners_sha256']
            key=(ppu,c['bank'])
            if key not in bg_cache:bg_cache[key]=Renderer(rom.chr_rom,replace(base,nametables=ppu)).render(bytes([248])*256,5,c['bank'])[1]
            bg=bg_cache[key]
            direct=a.direct_ko_strip and all(
                colors[bg[y][208+i]]==(114 if (0x87 if y in (145,151) else 0x33)>>i&1 else 0)
                for y in range(145,152) for i in range(8))
            if direct:
                direct=not any(208<=x<216 for y in range(145,152) for x in enemy_colors(rom,c,height,y,palette,bg[y]))
            for y in range(81,224):
                full=bytes(colors[v] for v in bg[y][8:232]);fg=enemy_colors(rom,c,height,y,palette,bg[y])
                direct_row=direct and 145<=y<=151
                actor=[[],[]];owner_values=[]
                for x,color in enumerate(full):
                    column=base.nametable*32+base.scroll_x//8+(x+16)//8
                    owner=owners[((column//32)&1)*1024+(y//8)*32+column%32];owner_values.append(owner)
                    if color!=blue and not(direct_row and 200<=x<208):actor[owner].append((x,color,0))
                points=actor[0]+actor[1]
                if not points:row_bindings.append(None);continue
                observations+=1
                signature=(full,bytes(owner_values),tuple(sorted(fg.items())),direct_row)
                if signature in solved:row_bindings.append(solved[signature]['recipe_index']);continue
                spi=None;remaining=actor
                if minimum(points)>77:
                    expected=bytearray(full)
                    for x,color in fg.items():expected[x-8]=color
                    if direct_row:expected[200:208]=bytes([blue])*8
                    best=None
                    for x in range(24,152):
                        if a.contain_foreground and fg and not (x<=min(fg) and max(fg)<x+64):continue
                        for fg_actor in (0,1):
                            parts=[[],[]];fragment=bytes(expected[x-8:x-8+64])
                            for at,color in enumerate(expected):
                                if color==blue or x-8<=at<x-8+64:continue
                                foreground=at+8 in fg
                                parts[fg_actor if foreground else owner_values[at]].append((at,color,int(foreground)))
                            combined=parts[0]+parts[1];clocks=minimum(combined)
                            if clocks>77:continue
                            dual=all(parts) and minimum(parts[0])+minimum(parts[1])+12<=77
                            choice=(not dual,clocks,sum(l for xx,cc,l in combined),-x)
                            if best is None or choice<best[0]:best=(choice,x,parts,fragment)
                    if best is None:
                        failures.append(dict(source=str(path),update=c['update'],row=y,pose=c['pose']));row_bindings.append(None);continue
                    _,x,remaining,fragment=best
                    token=tuple(256+color if at+x in fg else 0 if color==blue else
                        (0,114,255,183,23).index(color)+1
                        for at,color in enumerate(fragment))
                    tag=match if any(value>=256 for value in token) else -1
                    fragments.setdefault((tag,token),len(fragments));spi=(fragments[(tag,token)],x)
                    restored=bytearray([blue])*224;restored[x-8:x-8+64]=fragment
                    for at,color,flag in remaining[0]+remaining[1]:restored[at]=color
                    assert restored==expected
                if all(remaining) and minimum(remaining[0])+minimum(remaining[1])+12<=77:
                    mode='dual';entries=[add_function(part) for part in remaining]
                    clocks=minimum(remaining[0])+minimum(remaining[1])+12
                else:
                    mode='composite' if all(remaining) else 'single'
                    entries=[add_function(remaining[0]+remaining[1])];clocks=minimum(remaining[0]+remaining[1])
                mode_counts[mode]=mode_counts.get(mode,0)+1
                recipe_index=len(solved);row_bindings.append(recipe_index)
                solved[signature]=dict(mode=mode,entries=entries,minimum_clocks=clocks,spi=spi,recipe_index=recipe_index,
                    source=str(path),update=c['update'],row=y,direct_ko=direct_row)
            assert len(row_bindings)==143
            context_rows.append(dict(source=str(path),context_index=context_index,update=c['update'],rows=row_bindings))
    report=dict(component_only=True,runtime_integrated=False,full_pose_coverage=False,
        source_bindings=bindings,direct_ko_strip=a.direct_ko_strip,contain_foreground=a.contain_foreground,observations=observations,
        unique_recipes=len(solved),mode_counts=mode_counts,functions=len(functions),
        reused_legacy_functions=sum(f['legacy_row'] is not None for f in functions),
        new_functions=sum(f['legacy_row'] is None for f in functions),
        spi_fragments=len(fragments),geometry_fits=not failures,failures=failures,
        raw_opaque_stores=sum(len(f['points']) for f in functions),
        maximum_minimum_clocks=max((r['minimum_clocks'] for r in solved.values()),default=0))
    (a.output/'functions.json').write_text(json.dumps(functions)+'\n')
    (a.output/'recipes.json').write_text(json.dumps(list(solved.values()))+'\n')
    (a.output/'contexts.json').write_text(json.dumps(context_rows)+'\n')
    (a.output/'spi-rows.json').write_text(json.dumps([dict(match=tag,pixels=list(token)) for tag,token in fragments])+'\n')
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:len(v) if isinstance(v,list) else v for k,v in report.items() if k!='source_bindings'},indent=2))
if __name__=='__main__':main()
