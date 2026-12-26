#!/usr/bin/env python3
"""Collect exact SPI inputs from every captured native field, with row memoization.

Keeps original MMC2 latch order, sprite-zero scroll split, OAM priority and port
foreground colors. Equal row results are memoized; no source field is sampled
away. Output deduplicates storage, retaining all origin constraints.
"""
import argparse,hashlib,json
from dataclasses import replace
from pathlib import Path
from build_spi_fight_assets import Renderer,extract_background,pattern_row
from compile_spi_fight_latch_candidates import mmc2_trigger_for_address
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
from native_port_palette import palette as port_palette
from probe_native_mac_overflow import enemy_colors

ROOT=Path(__file__).resolve().parents[1]
LINE_CACHE={};PATTERN_CACHE={}


class CachedRenderer(Renderer):
    def __init__(self,chr_rom,background):
        super().__init__(chr_rom,background);self.fetch_rows={}

    def background_line(self,y,high,high_fe):
        coarse=(self.background.scroll_y+y)//8;fine=(self.background.scroll_y+y)&7
        if coarse not in self.fetch_rows:
            fetched=[self.background.fetch(y,i) for i in range(34)]
            self.fetch_rows[coarse]=(bytes(t for t,f,p in fetched),bytes(p for t,f,p in fetched))
        tiles,palettes=self.fetch_rows[coarse];key=tiles+palettes+bytes((fine,high,high_fe))
        if key not in LINE_CACHE:
            pixels=bytearray()
            for tile,palette in zip(tiles,palettes):
                bank=high_fe if high else 0;offset=bank*4096+tile*16+fine
                lo,hi=self.chr_rom[offset],self.chr_rom[offset+8];pattern=(lo,hi,palette)
                if pattern not in PATTERN_CACHE:
                    PATTERN_CACHE[pattern]=bytes(palette*4+v if v else 0 for bit in range(7,-1,-1)
                        for v in [((lo>>bit)&1)|(((hi>>bit)&1)<<1)])
                pixels+=PATTERN_CACHE[pattern]
                trigger=mmc2_trigger_for_address(0x1000+tile*16+fine+8)
                if trigger:high=trigger-1
            LINE_CACHE[key]=(bytes(pixels[8:248]),high)
        return LINE_CACHE[key]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture',type=Path,required=True)
    p.add_argument('--geometry',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--background-overdraw',action='store_true')
    p.add_argument('--verify-lines',action='store_true',help='Compare every memoized result with the independent original renderer')
    p.add_argument('--limit',type=int,help='Diagnostic field count; full coverage is reported false')
    p.add_argument('--row-dispatch',type=Path,help='Use native semantic glyph/OAM row selection')
    p.add_argument('--compiled',type=Path,help='Drawing catalog including linked composite functions')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);dest=a.output/'spi-rows.json'
    dest.write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    capture_path=a.capture/'contexts.json';raw=capture_path.read_bytes();data=json.loads(raw)
    case_path=Path(data['source_case']);case=json.loads(case_path.read_bytes());entry=case_path.parent/case['entry_file']
    height=entry.read_bytes()[0x80];rom=read_ines(ROOT/'assets/punchout.nes');assert data['rom_sha256']==hashlib.sha256((ROOT/'assets/punchout.nes').read_bytes()).hexdigest()
    base=extract_background(rom.prg);background_colors=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in read_fight_profiles(rom.prg)[0].masked);blue=background_colors[0]
    palette=bytes([0])*16+port_palette(case['match'])
    contexts={} if a.row_dispatch else {c['context_index']:c['rows'] for c in json.loads((a.geometry/'contexts.json').read_text()) if c['source']==str(capture_path.resolve())}
    functions=json.loads(((a.compiled if a.row_dispatch else a.geometry)/'functions.json').read_text());recipes=json.loads((a.geometry/'recipes.json').read_text());fragments=json.loads((a.geometry/'spi-rows.json').read_text())
    dispatch=None
    if a.row_dispatch:
        from native_row_dispatch import Dispatch
        assert a.compiled,'State dispatch requires the complete linked function catalog'
        dispatch=Dispatch(a.row_dispatch,ROOT/'build/native-glyph-catalog-v39')
    files=[capture_path,case_path,entry,Path(__file__),ROOT/'tools/native_port_palette.py',ROOT/'tools/build_spi_fight_assets.py',
        ROOT/'tools/probe_native_mac_overflow.py',ROOT/'tools/native_fg_overdraw.py',ROOT/'default/PUNCHOUT.UZE',*a.geometry.glob('*.json')]
    if dispatch:
        files += [ROOT/'tools/native_row_dispatch.py',a.row_dispatch/'validation.json',a.row_dispatch/'groups.json',
            a.row_dispatch/'plans.json',a.row_dispatch/'state.so',*a.compiled.glob('*.json')]
    bindings={str(f.resolve()):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    unique=set();checked=set();fields=0;observations=0;memo={};line_checks=0;heavy=0;overdrawn=left_clipped=0
    for field in data['fields'][:a.limit]:
        c=data['contexts'][field['context_index']];key=(field['context_index'],field['display_scroll'])
        if key in memo:
            fields+=1;observations+=144;continue
        ppu=(a.capture/c['ppu_file']).read_bytes();assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
        top=CachedRenderer(rom.chr_rom,replace(base,nametables=ppu,scroll_x=entry.read_bytes()[0x13]))
        bottom=CachedRenderer(rom.chr_rom,replace(base,nametables=ppu,scroll_x=field['display_scroll']))
        if a.verify_lines:
            refs=[Renderer(rom.chr_rom,top.background),Renderer(rom.chr_rom,bottom.background)];ref_high=refs[0].prime_high_latch(0)
        high=top.prime_high_latch(0);screen=[];fine=[]
        for y in range(224):
            which=int(y>c['oam'][0]+1);renderer=(top,bottom)[which]
            pixels,high=renderer.background_line(y,high,c['bank'])
            if a.verify_lines:
                reference,ref_high=refs[which].background_line(y,ref_high,c['bank'])
                assert (pixels,high)==(reference,ref_high),('Cached renderer mismatch',field['update'],y)
                line_checks+=1
            screen.append(pixels);fine.append(renderer.background.scroll_x&7)
        rows=contexts[field['context_index']] if dispatch is None else None
        selected=dispatch.frame(ppu,c['oam'],height,c['low_fe'],c['bank'],case['match'],entry.read_bytes()[0x13],field['display_scroll']) if dispatch else None
        for y in range(80,224):
            rid=rows[y-81] if rows is not None and y>=81 else None;r=recipes[rid] if rid is not None else None
            if selected is not None:
                plan=selected[y];r=dict(entries=plan['draws'],spi_follows_scroll=plan['spi_follows_scroll'],
                    spi=None if plan['spi'] is None else [dict(pixels=plan['spi']['pixels']),plan['spi']['x']])
            if r and r['spi']:
                assert field['display_scroll']==176 or r.get('spi_follows_scroll'),('Heavy row needs viewport-aware composition',field['update'],y,field['display_scroll'])
                index,x=r['spi']
                if r.get('spi_follows_scroll'):x+=176-field['display_scroll']
                token=index['pixels'] if selected is not None else fragments[index]['pixels'];heavy+=1
                row=bytes(t-256 if t>=256 else blue if not t else (1,114,255,183,23)[t-1] for t in token)
            else:
                foreground=enemy_colors(rom,c,height,y,palette,screen[y][fine[y]:])
                x=max(24,min(min(foreground,default=88),151))
                assert not foreground or max(foreground)<x+64,('Foreground too wide',field['update'],y)
                if a.background_overdraw:
                    from native_fg_overdraw import covered_foreground
                    foreground,x,added,clipped=covered_foreground(rom,c,height,y,palette,screen[y][fine[y]:],
                        background_colors,foreground,x,r,functions,field['display_scroll'])
                    overdrawn+=added;left_clipped+=clipped
                pixels=bytearray([blue])*64
                for at,value in foreground.items():pixels[at-x]=value
                row=bytes(pixels)
            unique.add((x,row));observations+=1
        memo[key]=True;checked.add(field['context_index']);fields+=1
        if fields%500==0:print(json.dumps(dict(fields=fields,contexts=len(checked),unique_rows=len(unique))),flush=True)
    for name,digest in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
    report=dict(passed=True,status='complete',component_only=True,runtime_integrated=False,
        match=case['match'],semantic_mac_black=1,port_foreground_palette=True,all_capture_fields=a.limit is None,
        observed_fields=fields,observations=observations,unique_context_scroll_pairs=len(memo),
        distinct_contexts=len(checked),heavy_rows=heavy,background_overdraw=a.background_overdraw,
        pixels_restored_by_compiled_background=overdrawn,pixels_remaining_clipped=left_clipped,independent_background_line_checks=line_checks,
        state_based_row_selection=dispatch is not None,capture_recipe_indices_used=dispatch is None,
        unique_rows=[dict(x=x,semantic_pixels=row.hex()) for x,row in sorted(unique)],
        source_capture_sha256=hashlib.sha256(raw).hexdigest(),source_bindings=bindings)
    dest.write_text(json.dumps(report)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('unique_rows','source_bindings')}))
if __name__=='__main__':main()
