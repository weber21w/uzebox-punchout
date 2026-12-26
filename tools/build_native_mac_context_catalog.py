#!/usr/bin/env python3
"""Compile full-width native PPU row patches, including two-channel overflow.

This is a catalog/storage diagnostic. It preserves both nametables and the
retained actors in every written row. Runtime integration, all-field sprite
changes and complete pose reachability remain separate validation gates.
"""
import argparse,hashlib,json
from pathlib import Path
from dataclasses import replace
from build_native_mac_catalog import unpack_functions
from build_spi_fight_assets import Renderer,extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
from probe_native_mac_overflow import cost
from test_native_mac_composite_rows import program_for,REGS

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--contexts',type=Path,nargs='+',required=True)
    p.add_argument('--overflow',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    split=json.loads((a.overflow/'validation.json').read_text());assert split['all_splits_exact']
    fragments=json.loads((a.overflow/'spi-rows.json').read_text())
    compiled=json.loads((a.overflow/'compiled-rows.json').read_text())
    by_row={(r['source'],r['update'],r['row']):r for r in compiled}
    overrides={(r['source'],r['update'],r['row']):r for r in split['overflows']}
    legacy=unpack_functions(ROOT/'build/triplet-mac-victory-fixed/mac_rows.inc')
    legacy_lookup={key:index for index,key in enumerate(legacy)}
    rom=read_ines(ROOT/'assets/punchout.nes');base=extract_background(rom.prg)
    pal=read_fight_profiles(rom.prg)[0].masked;colors=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in pal);blue=colors[0]
    functions=[];function_lookup={};patches=[];patch_lookup={};contexts={};conflicts=[];observations=[];bindings={}
    reused=set();row_checks=0
    def function(points):
        nonlocal row_checks
        left,ops,clocks=program_for(points);row_checks+=1
        key=tuple(ops)
        if key not in function_lookup:
            index=len(functions);function_lookup[key]=index
            simple=tuple(sorted(f' std Y+{x-left},r{REGS[color]}' for x,color,lookup in points)) if all(not v[2] for v in points) else ()
            old=legacy_lookup.get(simple) if simple or not points else None
            if old is not None:reused.add(old)
            functions.append(dict(points=[[x-left,color,lookup] for x,color,lookup in points],
                ops=ops,minimum_clocks=clocks,legacy_row=old))
        return function_lookup[key],left
    for source in a.contexts:
        path=source/'contexts.json' if source.is_dir() else source;path=path.resolve();data=json.loads(path.read_text())
        bindings[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
        case=json.loads(Path(data['source_case']).read_text());match=case['match']
        for c in data['contexts']:
            rows=sorted({((addr-0x2000)%1024//32)*8+i for addr,v in c['mac_writes']
                if 0x2000<=addr<0x2800 and (addr-0x2000)%1024<960 for i in range(8)
                if 81<=((addr-0x2000)%1024//32)*8+i<224})
            if not rows:continue
            ppu=(path.parent/c['ppu_file']).read_bytes();assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
            px=Renderer(rom.chr_rom,replace(base,nametables=ppu)).render(bytes([248])*256,5,c['bank'])[1]
            commands=[]
            for y in rows:
                rgb=bytes(colors[v] for v in px[y][8:232]);lookup=(str(path),c['update'],y)
                if cost(rgb,blue)>77:
                    assert lookup in by_row,('Unsplit heavy row',lookup)
                    row=by_row[lookup];over=overrides[lookup]
                    points=row['pixels'];spi=(over['spi_row'],over['spi_x'])
                else:
                    points=[[x,color,0] for x,color in enumerate(rgb) if color!=blue];spi=(-1,0)
                fid,left=function(points);commands.append((y,fid,left,*spi))
                # Independently reconstruct the original background for ordinary
                # rows. Overflow composites are checked by their own OAM-aware
                # encoder and linked AVR row test.
                if spi[0]<0:
                    restored=bytearray([blue])*224
                    for x,color,lookup in functions[fid]['points']:restored[left+x]=color
                    assert restored==rgb
            signature=tuple(commands)
            if signature not in patch_lookup:
                patch_lookup[signature]=len(patches);patches.append(commands)
            patch=patch_lookup[signature];key=(match,c['pose'],c['getup'],c['referee'],c['bank'])
            if key in contexts and contexts[key]!=patch:
                conflicts.append(dict(key=key,old=contexts[key],new=patch,source=str(path),update=c['update']))
            else:contexts[key]=patch
            observations.append(dict(source=str(path),update=c['update'],key=key,patch=patch))
    normal=sum(all(not p[2] for p in r['points']) and all(op.strip().startswith(('std ','nop','ret')) for op in r['ops']) for r in functions)
    heavy_y=sorted({r['row'] for r in compiled})
    report=dict(component_only=True,runtime_integrated=False,full_pose_coverage=False,
        all_field_graphics_verified=False,observations=len(observations),contexts=len(contexts),
        patches=len(patches),functions=len(functions),simple_store_functions=normal,
        reused_legacy_functions=len(reused),new_functions=sum(r['legacy_row'] is None for r in functions),
        unused_legacy_functions=len(legacy)-len(reused),verified_written_rows=row_checks,
        maximum_drawing_clocks=max(r['minimum_clocks'] for r in functions),
        context_key_conflicts=conflicts,spi_fragments=len(fragments),
        spi_override_first=min(heavy_y),spi_override_last=max(heavy_y),
        persistent_spi_override_bytes=(max(heavy_y)-min(heavy_y)+1)*3,
        raw_patch_rows=sum(len(r) for r in patches),source_bindings=bindings,
        overflow_manifest_sha256=hashlib.sha256((a.overflow/'validation.json').read_bytes()).hexdigest())
    (a.output/'functions.json').write_text(json.dumps(functions)+'\n')
    (a.output/'patches.json').write_text(json.dumps(patches)+'\n')
    (a.output/'contexts.json').write_text(json.dumps([dict(key=k,patch=v) for k,v in sorted(contexts.items())])+'\n')
    (a.output/'observations.json').write_text(json.dumps(observations)+'\n')
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:len(v) if isinstance(v,list) else v for k,v in report.items() if k!='source_bindings'},indent=2))
if __name__=='__main__':main()
