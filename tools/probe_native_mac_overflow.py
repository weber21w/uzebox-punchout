#!/usr/bin/env python3
"""Measure exact two-channel encoding of native Mac/referee overflow rows.

Only rows exceeding the 77-clock drawing slot need an SPI fragment. Other
rows retain their compiled drawing functions. This is a storage/component
probe, not a playable build or a proof of all native pose combinations.
"""
import argparse,json,struct
from collections import Counter
from pathlib import Path
from dataclasses import replace
from build_spi_fight_assets import Renderer,extract_background,pattern_row
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
from probe_128k_round_buffers import resource
from probe_128k_handoff_prep import pose_pixels
from prototype_128k_fight import unpack_padded
from roster_triplet_codec import build as encode_rows
from roster_triplet_codec import palette_slots,variants,TripletCapacityError
from build_triplet_atlas import overlap_pack
ROOT=Path(__file__).resolve().parents[1]

def cost(pixels,blue,enemy=None):
    used=[i for i,v in enumerate(pixels) if v!=blue]
    if not used:return 4
    # AVR STD accepts offsets 0..63. Restore Y after each 63-byte shift.
    shifts=max(0,(used[-1]-used[0]-1)//63)
    loads=set()
    if enemy:
        for x in used:
            if x+8 in enemy or pixels[x] not in (0,114,255,183,23):
                loads.add(((x-used[0])//63,pixels[x]))
    return 2*len(used)+4+4*shifts+2*len(loads)

def enemy_opaque(rom,c,height,y):
    occupied=set();oam=c['oam']
    for index in range(3,64):
        sy,tile,attr,sx=oam[index*4:index*4+4];sy+=1
        if not sy<=y<sy+height:continue
        row=y-sy
        if attr&128:row=height-1-row
        bank=c['bank'] if height==16 and tile&1 else c['low_fe']
        first=tile&254 if height==16 else tile
        lo,hi=pattern_row(rom.chr_rom,bank,first+row//8,row%8)
        for dx in range(8):
            bit=dx if attr&64 else 7-dx
            if (lo|hi)>>bit&1 and 8<=sx+dx-8<232:occupied.add(sx+dx-8)
    return occupied

def enemy_colors(rom,c,height,y,palette,background):
    """Port-style OAM priority, including original background-priority bits."""
    owned=set();visible={};oam=c['oam']
    for index in range(3,64):
        sy,tile,attr,sx=oam[index*4:index*4+4];sy+=1
        if not sy<=y<sy+height:continue
        row=height-1-(y-sy) if attr&128 else y-sy
        bank=c['bank'] if height==16 and tile&1 else c['low_fe']
        lo,hi=pattern_row(rom.chr_rom,bank,(tile&254 if height==16 else tile)+row//8,row%8)
        for dx in range(8):
            x=sx+dx-8;bit=dx if attr&64 else 7-dx
            value=(lo>>bit&1)|((hi>>bit&1)<<1)
            if not 8<=x<232 or not value or x in owned:continue
            owned.add(x)
            if not(attr&32 and background[x]&3):visible[x]=palette[16+4*(attr&3)+value]
    return visible

def mutable_colors(fight,crowd,rows,required=None,counts=(6,6,6,6,6,6)):
    """Assign the existing six six-code runs to the actual first-RGB demand."""
    if required is None:required=Counter(t[0] for t in {t for row in set(rows) for t in variants(row,fight[48])[0][:-1]})
    best=None
    for start in range(64,221):
        capacity=Counter({v:len(codes) for v,codes in palette_slots(fight,crowd,start).items()})
        for color in fight[48:54]:capacity[color]-=6
        selected=[]
        for n in counts:
            color=max(required,key=lambda c:(min(n,max(0,required[c]-capacity[c])),required[c]-capacity[c],-c))
            selected.append(color);capacity[color]+=n
        deficit=sum(max(0,n-capacity[c]) for c,n in required.items())
        key=(deficit,start,selected)
        if best is None or key<best[0]:best=(key,selected)
    return best[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--contexts',type=Path,nargs='+',required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--codec',action='store_true')
    p.add_argument('--replace-font',action='store_true',help='Remove the superseded approximate referee/get-up font rows')
    p.add_argument('--reassign-mutable',action='store_true',help='Measure flexible colors in the same six palette runs')
    p.add_argument('--keep-first-green-inline',action='store_true',help='Keep green first-channel pixels in compiled drawing functions')
    p.add_argument('--contain-enemy',action='store_true',help='Require the SPI window to contain all foreground opponent pixels')
    p.add_argument('--compose-enemy',action='store_true',help='Merge captured OAM; allow compiled pixels to load extra colors from the RGB LUT')
    p.add_argument('--allow-fragment-rephase',action='store_true')
    p.add_argument('--mutable-counts',nargs=6,type=int,default=[6]*6)
    p.add_argument('--codec-matches',nargs='+',type=int,default=list(range(14)))
    p.add_argument('--simplify-fragments',action='store_true',help='Move complete rare triplets into spare compiled drawing cycles')
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    rom=read_ines(ROOT/'assets/punchout.nes');base=extract_background(rom.prg)
    profiles=read_fight_profiles(rom.prg)
    pal=profiles[0].masked;colors=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in pal);blue=colors[0]
    extras={};overflows=[];failures=[];overlaps=[];maxcost=0;observations=0;records=[]
    for source in a.contexts:
      path=source/'contexts.json' if source.is_dir() else source;data=json.loads(path.read_text())
      case=Path(data['source_case']);case_data=json.loads(case.read_text())
      height=(case.parent/case_data['entry_file']).read_bytes()[0x80]
      source_match=case_data['match']
      enemy_palette=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in profiles[source_match].masked)
      for c in data['contexts']:
        rows=sorted({((addr-8192)%1024//32)*8+i for addr,v in c['mac_writes']
            if 8192<=addr<10240 and (addr-8192)%1024<960 for i in range(8)
            if 81<=((addr-8192)%1024//32)*8+i<224})
        if not rows:continue
        px=Renderer(rom.chr_rom,replace(base,nametables=(path.parent/c['ppu_file']).read_bytes())).render(bytes([248])*256,5,c['bank'])[1]
        for y in rows:
            expected=bytearray(colors[v] for v in px[y][8:232]);foreground={};observations+=1
            # Ordinary rows already fit the independent existing channels.
            # Only original over-budget background rows need replacement.
            if cost(expected,blue)<=77:continue
            if a.compose_enemy and 'oam' in c:
                foreground=enemy_colors(rom,c,height,y,enemy_palette,px[y])
                for x,v in foreground.items():expected[x-8]=v
            before=cost(expected,blue,foreground)
            best=None;occupied=enemy_opaque(rom,c,height,y) if 'oam' in c else set()
            for x in range(24,152):
                if a.contain_enemy and occupied and not all(x<=p<x+64 for p in occupied):continue
                mac=bytearray(expected);mac[x-8:x-8+64]=bytes([blue])*64;spi=bytearray(expected[x-8:x-8+64])
                if a.keep_first_green_inline:
                    for i in range(0,64,3):
                        if spi[i]==114:mac[x-8+i]=spi[i];spi[i]=blue
                    # Keep the drawing deadline even when a foreground boxer
                    # forces a less favorable SPI window. Move only as many
                    # first-channel pixels back as are needed to fit.
                    for i in range(0,64,3):
                        if cost(mac,blue,foreground)<=77:break
                        if mac[x-8+i]==114 and spi[i]==blue:
                            spi[i]=114;mac[x-8+i]=blue
                after=cost(mac,blue,foreground)
                key=(after,-x)
                if best is None or key<best[0]:best=(key,x,bytes(mac),bytes(spi))
            assert best is not None,(c['pose'],y,'No SPI window contains opponent')
            _,x,mac,spi=best;after=cost(mac,blue,foreground);maxcost=max(maxcost,after)
            assert all(m==blue or s==blue for m,s in zip(mac[x-8:x-8+64],spi))
            restored=bytearray([blue])*224;restored[x-8:x-8+64]=spi
            for i,v in enumerate(mac):
                if v!=blue:restored[i]=v
            assert restored==expected
            token=tuple(0 if v==blue else (0,114,255,183,23).index(v)+1 if v in (0,114,255,183,23) else 256+v for v in spi)
            tag=source_match if any(v>=256 for v in token) else -1
            key=(tag,token);extras.setdefault(key,len(extras))
            item=dict(source=str(path.resolve()),update=c['update'],pose=c['pose'],row=y,
                before_cycles=before,mac_cycles=after,spi_x=x,spi_row=extras[key],source_match=source_match)
            overflows.append(item)
            records.append(dict(item=item,x=x,mac=bytearray(mac),spi=bytearray(spi),
                expected=bytes(expected),foreground=foreground,blue=blue,match=source_match))
            if after>77:failures.append(item)
            if 'oam' in c:
                if occupied:overlaps.append(dict(**item,enemy_pixels=sorted(occupied)))
    simplified=0
    if a.simplify_fragments:
        occurrences={}
        for index,r in enumerate(records):
            for at in range(0,63,3):
                word=bytes(r['spi'][at:at+3])
                if word==bytes([r['blue']])*3:continue
                occurrences.setdefault(word,{}).setdefault(index,[]).append(at)
        # Joe's body uses these colors. Novel Mac-colored triplets consume
        # scarce palette slots; moving a whole triplet creates only blank.
        ordinary={216,10,22,95,175,255}
        for word,where in sorted(occurrences.items(),key=lambda v:(all(c in ordinary for c in v[0]),
                v[0][0] not in (114,183),sum(map(len,v[1].values())),v[0])):
            candidates={};valid=True
            for index,positions in where.items():
                r=records[index];mac=bytearray(r['mac'])
                for at in positions:
                    for channel in range(3):
                        value=r['spi'][at+channel]
                        if value!=r['blue']:mac[r['x']-8+at+channel]=value
                if cost(mac,r['blue'],r['foreground'])>77:valid=False;break
                candidates[index]=mac
            if not valid:continue
            for index,positions in where.items():
                r=records[index];r['mac']=candidates[index]
                for at in positions:r['spi'][at:at+3]=bytes([r['blue']])*3
            simplified+=1
        extras={};failures=[];maxcost=0
        for r in records:
            after=cost(r['mac'],r['blue'],r['foreground']);maxcost=max(maxcost,after)
            token=tuple(0 if v==r['blue'] else (0,114,255,183,23).index(v)+1 if v in (0,114,255,183,23) else 256+v for v in r['spi'])
            key=(r['match'] if any(v>=256 for v in token) else -1,token);extras.setdefault(key,len(extras))
            r['item'].update(mac_cycles=after,spi_row=extras[key])
            canvas=bytearray([r['blue']])*224;canvas[r['x']-8:r['x']-8+64]=r['spi']
            for i,v in enumerate(r['mac']):
                if v!=r['blue']:canvas[i]=v
            assert canvas==r['expected'],'Simplification changed a pixel'
            if after>77:failures.append(r['item'])
        for overlap in overlaps:
            item=next(r['item'] for r in records if all(r['item'][k]==overlap[k] for k in ('source','update','row')))
            overlap.update(item)
    codec=[]
    if a.codec:
      cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
      for match in a.codec_matches:
        fight=resource(cartridge,match);crowd=resource(cartridge,96+match)
        n,h=struct.unpack_from('<HB',fight,10);rows=[]
        for pose in range(n):
            body=pose_pixels(fight,pose)
            rows.extend(bytes(fight[48+v] for byte in body[y*32:y*32+32] for v in (byte>>4,byte&15)) for y in range(h))
        at=struct.unpack_from('<I',fight,44)[0]-32768;common=unpack_padded(fight[at:],fight[20]*256)
        if not a.replace_font:
            rows.extend(bytes(fight[48+v] for byte in common[19024+y*32:19056+y*32] for v in (byte>>4,byte&15)) for y in range(104))
        added=[bytes(fight[48] if not v else v-256 if v>=256 else (0,114,255,183,23)[v-1] for v in token)
            for tag,token in extras if tag in (-1,match)]
        rows.extend(added)
        try:
            assigned=mutable_colors(fight,crowd,rows,counts=a.mutable_counts) if a.reassign_mutable else None
            attempts=[]
            for attempt in range(6):
                attempts.append(assigned)
                try:
                    encoded,tables,report=encode_rows(fight,crowd,rows,align_blue=True,mutable_colors=assigned,
                        fixed_phase_rows=added if a.keep_first_green_inline and not a.allow_fragment_rephase else (),mutable_counts=a.mutable_counts)
                    break
                except TripletCapacityError as error:
                    if not a.reassign_mutable or attempt==5:raise
                    assigned=mutable_colors(fight,crowd,rows,error.required,counts=a.mutable_counts)
            pool,_=overlap_pack(record for phase,record in encoded.values())
            old=json.loads((ROOT/f'build/128k-triplet-atlas/fight-{match:02}.json').read_text())
            item=dict(match=match,encodable=True,rows=len(encoded),row_pool_bytes=len(pool),
                pool_growth=len(pool)-old['row_pool_bytes'],mutable_colors=assigned,mutable_counts=a.mutable_counts,assignment_attempts=attempts,codec=report)
        except AssertionError as error:item=dict(match=match,encodable=False,error=str(error))
        codec.append(item);print('CODEC',json.dumps(item),flush=True)
    report=dict(prototype=True,runtime_integrated=False,full_pose_coverage=False,
        observed_rows=observations,overflow_observations=len(overflows),unique_spi_rows=len(extras),
        all_splits_exact=not failures,maximum_remaining_mac_cycles=maxcost,legacy_font_removed=a.replace_font,
        green_first_channel_compiled=a.keep_first_green_inline,spi_contains_enemy=a.contain_enemy,
        captured_foreground_composed=a.compose_enemy,extra_compiled_colors_use_lut=True,
        triplet_words_moved_to_compiled_rows=simplified,
        failures=failures,enemy_overlap_observations=overlaps,overflows=overflows,codec=codec)
    (a.output/'spi-rows.json').write_text(json.dumps([dict(match=tag,pixels=list(v)) for tag,v in extras])+'\n')
    compiled=[]
    for r in records:
        pixels=[(i,v,int(i+8 in r['foreground'] or v not in (0,114,255,183,23)))
            for i,v in enumerate(r['mac']) if v!=r['blue']]
        compiled.append(dict(source=r['item']['source'],update=r['item']['update'],row=r['item']['row'],
            match=r['match'],pixels=pixels,estimated_cycles=r['item']['mac_cycles']))
    (a.output/'compiled-rows.json').write_text(json.dumps(compiled)+'\n')
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:len(v) if isinstance(v,list) else v for k,v in report.items() if k!='codec'},indent=2),flush=True)
if __name__=='__main__':main()
