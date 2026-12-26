#!/usr/bin/env python3
"""Move eligible native drawing rows into SPI without changing semantic pixels.

Every observed use is checked. Every viewport displacement is checked against the original PPU background.
Recipes with foreground pixels currently require zero viewport displacement.
Visible opponent pixels must fit in the same SPI window; remaining BG stores
keep their original colors/positions and their 77-clock ABI.
"""
import argparse,hashlib,json
from dataclasses import replace
from collections import Counter,defaultdict
from pathlib import Path
from build_native_mac_catalog import unpack_functions
from probe_native_mac_dual_geometry import minimum
from probe_native_mac_overflow import enemy_colors
from native_port_palette import palette as port_palette
from extract_chr_graphics import read_ines
from test_native_mac_composite_rows import program_for,REGS
from collect_native_mac_spi_rows import CachedRenderer
from build_spi_fight_assets import extract_background
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--geometry',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--min-row',type=int,default=200)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    functions=json.loads((a.geometry/'functions.json').read_text());recipes=json.loads((a.geometry/'recipes.json').read_text())
    original_functions=list(functions);original_recipes=json.loads((a.geometry/'recipes.json').read_text())
    fragments=json.loads((a.geometry/'spi-rows.json').read_text());context_rows=json.loads((a.geometry/'contexts.json').read_text())
    grouped=defaultdict(dict)
    for c in context_rows:grouped[c['source']][c['context_index']]=c['rows']
    use=defaultdict(lambda:dict(rows=set(),scrolls=set(),matches=set(),examples=[]))
    sources={};bindings={str(f.resolve()):hashlib.sha256(f.read_bytes()).hexdigest() for f in a.geometry.glob('*.json')}
    for name,ctx in grouped.items():
        path=Path(name);raw=path.read_bytes();capture=json.loads(raw);case_path=Path(capture['source_case']);case=json.loads(case_path.read_bytes())
        entry=case_path.parent/case['entry_file'];height=entry.read_bytes()[0x80];bindings[name]=hashlib.sha256(raw).hexdigest()
        bindings[str(case_path.resolve())]=hashlib.sha256(case_path.read_bytes()).hexdigest();bindings[str(entry.resolve())]=hashlib.sha256(entry.read_bytes()).hexdigest()
        pairs={(f['context_index'],f['display_scroll']) for f in capture['fields']}
        sources[name]=(capture,case['match'],height)
        for index,scroll in sorted(pairs):
            for y,rid in enumerate(ctx[index],81):
                if rid is None:continue
                u=use[rid];u['rows'].add(y);u['scrolls'].add(scroll);u['matches'].add(case['match'])
                u['examples'].append((name,index,y,scroll))
    rom=read_ines(ROOT/'assets/punchout.nes');base=extract_background(rom.prg)
    bg_colors=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in read_fight_profiles(rom.prg)[0].masked)
    for filename in (Path(__file__),ROOT/'tools/collect_native_mac_spi_rows.py',ROOT/'tools/native_port_palette.py',ROOT/'assets/punchout.nes'):
        bindings[str(filename.resolve())]=hashlib.sha256(filename.read_bytes()).hexdigest()
    backgrounds={};background_checks=0
    def actual_background(name,index,scroll):
        key=(name,index,scroll)
        if key not in backgrounds:
            capture,match,height=sources[name];c=capture['contexts'][index];folder=Path(name).parent
            ppu=(folder/c['ppu_file']).read_bytes();assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
            case=json.loads(Path(capture['source_case']).read_bytes());entry=(Path(capture['source_case']).parent/case['entry_file']).read_bytes()
            top=CachedRenderer(rom.chr_rom,replace(base,nametables=ppu,scroll_x=entry[0x13]))
            bottom=CachedRenderer(rom.chr_rom,replace(base,nametables=ppu,scroll_x=scroll))
            high=top.prime_high_latch(0);rows={}
            for y in range(224):
                renderer=top if y<=c['oam'][0]+1 else bottom
                raw,high=renderer.background_line(y,high,c['bank'])
                if y>=a.min_row:
                    fine=renderer.background.scroll_x&7;raw=raw[8+fine:232+fine]
                    rows[y]=(bytes(bg_colors[v] for v in raw),bytes(bool(v&3) for v in raw))
            backgrounds[key]=rows
        return backgrounds[key]
    lookup={tuple(f['ops']):i for i,f in enumerate(functions)}
    legacy={v:i for i,v in enumerate(unpack_functions(ROOT/'build/triplet-mac-victory-fixed/mac_rows.inc'))}
    def identify(points):
        left,ops,clocks=program_for(points);key=tuple(ops)
        if key not in lookup:
            simple=tuple(sorted(f' std Y+{x-left},r{REGS[c]}' for x,c,l in points)) if all(not l for x,c,l in points) else None
            lookup[key]=len(functions);functions.append(dict(points=[[x-left,c,l] for x,c,l in points],
                ops=ops,minimum_clocks=clocks,legacy_row=legacy.get(simple) if simple is not None else None))
        return lookup[key],left if points else 88
    fragment_ids={(f['match'],tuple(f['pixels'])):i for i,f in enumerate(fragments)}
    promoted=[];rejected=Counter();observations=0
    for rid,u in sorted(use.items()):
        r=recipes[rid]
        if min(u['rows'])<a.min_row or r['spi'] is not None:continue
        points=[(left+x,c,l) for fid,left in r['entries'] for x,c,l in original_functions[fid]['points']]
        if any(l for x,c,l in points):rejected['compiled_foreground']+=1;continue
        bg={x:(0,114,255,183,23).index(c)+1 for x,c,l in points}
        seen=None;failed=False
        for name,index,y,scroll in u['examples']:
            capture,match,height=sources[name];c=capture['contexts'][index];delta=176-scroll
            translated={x+delta:v for x,v in bg.items()}
            if any(not 0<=x<224 for x in translated):failed=True;break
            expected_bg=bytearray([216])*224;expected_mask=bytearray(224)
            for x,value in translated.items():expected_bg[x]=(0,114,255,183,23)[value-1];expected_mask[x]=1
            actual,mask=actual_background(name,index,scroll)[y];background_checks+=1
            if actual!=expected_bg or mask!=expected_mask:failed=True;break
            fake=bytearray(240)
            for x in translated:fake[x+8]=1
            visible=enemy_colors(rom,c,height,y,bytes(16)+port_palette(match),fake)
            # Original ordinary rows draw BG after SPI. A front sprite at a
            # BG store requires a separate foreground-compositing strategy.
            if any(x-8 in translated for x in visible):failed=True;break
            fg={x-8:256+color for x,color in visible.items() if color!=216}
            if fg and u['scrolls']!={176}:failed=True;break
            canvas=dict(fg);canvas.update(bg);observations+=1
            signature=tuple(sorted(canvas.items()))
            if seen is not None and signature!=seen:failed=True;break
            seen=signature
        if failed:rejected['semantic_context_conflict']+=1;continue
        if fg and len(u['matches'])>1:rejected['shared_foreground_profile']+=1;continue
        best=None
        for origin in range(max(24,24-min(176-v for v in u['scrolls'])),min(151,151-max(176-v for v in u['scrolls']))+1):
            left=origin-8
            if any(not left<=x<left+64 for x in fg):continue
            remaining=[(x,c,0) for x,c,l in points if not left<=x<left+64]
            clocks=minimum(remaining)
            token=tuple(canvas.get(left+i,0) for i in range(64))
            key=(len(remaining),clocks,-origin)
            if best is None or key<best[0]:best=(key,origin,remaining,token)
        if best is None:rejected['foreground_too_wide']+=1;continue
        _,origin,remaining,token=best
        if len(remaining)>=len(points):rejected['no_stores_removed']+=1;continue
        rebuilt={origin-8+i:v for i,v in enumerate(token) if v}
        for x,c,l in remaining:assert x not in rebuilt;rebuilt[x]=(0,114,255,183,23).index(c)+1
        assert rebuilt==canvas,('Semantic pixel changed',rid)
        tag=next(iter(u['matches'])) if fg else -1;key=(tag,token)
        if key not in fragment_ids:
            fragment_ids[key]=len(fragments);fragments.append(dict(match=tag,pixels=list(token),fixed_phase=False))
        r.update(mode='single',entries=[identify(remaining)],minimum_clocks=minimum(remaining),
            spi=[fragment_ids[key],origin],promoted_bg_spi=True,spi_follows_scroll=u['scrolls']!={176})
        promoted.append(dict(recipe=rid,rows=sorted(u['rows']),uses=len(u['examples']),stores_removed=len(points)-len(remaining),remaining_stores=len(remaining)))
    before={fid for r in original_recipes for fid,left in r['entries']};after={fid for r in recipes for fid,left in r['entries']}
    for filename,digest in bindings.items():assert hashlib.sha256(Path(filename).read_bytes()).hexdigest()==digest
    for name,obj in [('functions.json',functions),('recipes.json',recipes),('spi-rows.json',fragments)]:
        (out/name).write_text(json.dumps(obj)+'\n')
    (out/'contexts.json').write_bytes((a.geometry/'contexts.json').read_bytes())
    report=json.loads((a.geometry/'validation.json').read_bytes());report.update(source_geometry=str(a.geometry.resolve()),
        source_geometry_files_sha256=bindings,promoted_recipes=len(promoted),promoted=promoted,
        promotion_min_row=a.min_row,promotion_context_observations=observations,
        promotion_background_rom_checks=background_checks,promotion_viewport_fields=len(backgrounds),
        removed_active_functions=len(before-after),removed_function_ids=sorted(before-after),
        active_functions=len(after),functions=len(functions),spi_fragments=len(fragments),
        semantic_pixels_exact=True,viewport_uses_checked=True,promotion_rejected=dict(rejected),
        mode_counts=dict(Counter(r['mode'] for r in recipes)),maximum_minimum_clocks=max(r['minimum_clocks'] for r in recipes),
        tool_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('promoted_recipes','removed_active_functions','active_functions','functions','spi_fragments','promotion_context_observations','promotion_rejected')}))
if __name__=='__main__':main()
