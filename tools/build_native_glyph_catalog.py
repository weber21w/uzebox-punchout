#!/usr/bin/env python3
"""Factor captured native backgrounds into exact live tile-strip keys.

This is the first dispatch stage, not final row recipes. Source keys use only
actor role, CHR bank/latch, tiles and palette attributes. Blank FD/FE still
change the latch before the first visible tile. No trace IDs are serialized.
"""
import argparse,hashlib,json,struct
from collections import Counter
from pathlib import Path
from dataclasses import replace
from build_spi_fight_assets import extract_background,Renderer
from extract_chr_graphics import read_ines

ROOT=Path(__file__).resolve().parents[1]


def normalize(actor,bank,high,tiles,palettes):
    first=0;last=len(tiles)
    while first<last and tiles[first]>=253:
        if tiles[first]==253:high=0
        elif tiles[first]==254:high=1
        first+=1
    while last>first and tiles[last-1]>=253:last-=1
    if first==last:return b'',first
    tiles=tiles[first:last];palettes=palettes[first:last];uniform=len(set(palettes))==1
    flags=actor|(high<<1)|(128|(palettes[0]<<2) if uniform else 0)
    packed=bytearray()
    if not uniform:
        for at in range(0,len(tiles),4):packed.append(sum(v<<(i*2) for i,v in enumerate(palettes[at:at+4])))
    return bytes([flags,bank,len(tiles)])+packed+bytes(tiles),first


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',nargs='+',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    bindings={}
    def read(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    rom=read_ines(ROOT/'assets/punchout.nes');read(ROOT/'assets/punchout.nes');base=extract_background(rom.prg)
    keys=set();queries={};observations=0;role_counts=Counter();fields=0
    for folder in a.captures:
        folder=folder.resolve();data=json.loads(read(folder/'contexts.json'));assert data['all_fields_captured']
        case_path=Path(data['source_case']);case=json.loads(read(case_path));entry=read(case_path.parent/case['entry_file'])
        samples={(f['context_index'],f['display_scroll']) for f in data['fields']};fields+=len(data['fields'])
        for index,scroll in sorted(samples):
            c=data['contexts'][index];ppu=read(folder/c['ppu_file']);assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
            top=replace(base,nametables=ppu,scroll_x=entry[0x13]);bottom=replace(top,scroll_x=scroll)
            high=Renderer(rom.chr_rom,top).prime_high_latch(0)
            for y in range(224):
                background=top if y<=c['oam'][0]+1 else bottom
                band=y//8;starts={};roles=[]
                if 11<=band<=27:
                    roles.append((0,0,list(range(1,9)) if band==27 else list(range(3,8))))
                if 17<=band<=22:roles.append((1,0,list(range(8,25))))
                if band==24:roles.append((1,1,list(range(24,32))))
                for fetch in range(34):
                    column=background.nametable*32+background.scroll_x//8+fetch
                    nt=(column//32)&1;col=column%32
                    for actor,table,cols in roles:
                        if nt==table and col==cols[0]:starts[actor]=high
                    tile,fy,palette=background.fetch(y,fetch)
                    if tile==253:high=0
                    elif tile==254:high=1
                for actor,table,cols in roles:
                    if actor not in starts:continue
                    tiles=[ppu[table*1024+band*32+x] for x in cols]
                    palettes=[(ppu[table*1024+960+band//4*8+x//4]>>(((band&2)<<1)|(x&2)))&3 for x in cols]
                    key,first=normalize(actor,c['bank'],starts[actor],tiles,palettes)
                    if key:keys.add(key)
                    query=(actor,c['bank'],starts[actor],bytes(tiles),bytes(palettes))
                    queries[query]=(key,first);observations+=1;role_counts[actor]+=1
        print('Factored live glyph inputs',folder.name,flush=True)
    # Direct first-tile membership/rank, followed by exact variant comparisons.
    # Rank prefixes avoid a linear bitmap scan and repeated binary-search I/O.
    groups={};ids={};ordered=[];blob=bytearray(34)
    struct.pack_into('<H',blob,0,len(keys));assert len(keys)<=512
    for key in keys:
        flags,bank,n=key[:3];packed=0 if flags&128 else (n+3)//4
        group=(flags&1)*8+bank*2+bool(flags&2);tile=key[3+packed]
        groups.setdefault(group,{}).setdefault(tile,[]).append(key)
    for group,by_tile in sorted(groups.items()):
        struct.pack_into('<H',blob,2+group*2,len(blob));minimum=min(by_tile);maximum=max(by_tile)
        nbytes=(maximum-minimum+8)//8;mask=bytearray(nbytes)
        for tile in by_tile:mask[(tile-minimum)//8]|=1<<((tile-minimum)&7)
        prefix=[];rank=0
        for value in mask:prefix.append(rank);rank+=value.bit_count()
        blob+=bytes((minimum,maximum))+mask+bytes(prefix)
        entries=len(blob);blob+=bytes(4*len(by_tile))
        for index,(tile,variants) in enumerate(sorted(by_tile.items())):
            struct.pack_into('<HH',blob,entries+index*4,len(blob),len(ordered)+1)
            blob.append(len(variants))
            for key in sorted(variants):
                ids[key]=len(ordered)+1;ordered.append(key)
                flags,bank,n=key[:3];packed=0 if flags&128 else (n+3)//4
                blob+=bytes((flags&0x8C,n))+key[3:3+packed]+key[4+packed:]
    keys=ordered;assert len(blob)<=3584
    (out/'glyphs.bin').write_bytes(blob)
    (out/'keys.json').write_text(json.dumps([k.hex() for k in keys])+'\n')
    (out/'queries.json').write_text(json.dumps([dict(actor=q[0],bank=q[1],high=q[2],tiles=q[3].hex(),palettes=q[4].hex(),expected=ids.get(k,0),first=first) for q,(k,first) in queries.items()])+'\n')
    read(Path(__file__))
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=True,component_only=True,runtime_integrated=False,first_dispatch_stage_only=True,
        final_row_templates_supplied=False,captured_fields=fields,strip_observations=observations,
        unique_input_strips=len(queries),nonblank_classes=len(keys),blob_bytes=len(blob),
        class_ids_are_not_context_ids=True,role_observations=dict(role_counts),source_bindings=bindings,
        blob_sha256=hashlib.sha256(blob).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_bindings'},indent=2))


if __name__=='__main__':main()
