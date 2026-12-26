"""Inventory original opponent pose tables and their referenced CHR bytes.

This measures storage, not a playable renderer or exhaustive gameplay states.
Relative selectors are applied to pose zero solely to inventory tile references.
"""
import json
import zlib
from pathlib import Path
from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import make_memory,read_headers,call_dispatch_routine
from extract_live_fight_graphics_selector_maps import candidates_for_map
from extract_palette_profiles import read_fight_profiles

ROOT=Path(__file__).resolve().parents[1]

def main():
    rom=read_ines(ROOT/'assets/punchout.nes')
    records=[];patterns={};reports=[];failures=[];unique_records=set()
    for h in read_headers(rom.prg):
        if h.raw_match>=14:continue
        seed=make_memory(rom.prg,h)
        seed[0xa0]=128;seed[0xa1]=0;call_dispatch_routine(seed,0xc890)
        states=[]
        for candidate in candidates_for_map(rom.prg,h,0):
            m=bytearray(seed);m[0xa0]=128;m[0xa1]=candidate.a1
            try:call_dispatch_routine(m,0xc890,400000)
            except Exception as exc:
                failures.append({'opponent':h.opponent,'selector':candidate.a1,'error':str(exc)})
                continue
            oam=bytes(m[0x20c:0x300]);bank=m[0xa9]&31;height=m[0x80]
            states.append(bytes((candidate.a1,bank,height))+oam)
            for i in range(0,len(oam),4):
                y,tile,attr,x=oam[i:i+4]
                if y>=239:continue
                table=(tile&1) if height==16 else 0
                first=(tile&254) if height==16 else tile
                for tile_id in range(first,first+(2 if height==16 else 1)):
                    b=(m[0x69]&31) if table else bank
                    key=(b,tile_id)
                    patterns[key]=rom.chr_rom[b*4096+tile_id*16:b*4096+tile_id*16+16]
        block=b''.join(states);records.extend(states);unique_records.update(states)
        reports.append({'opponent':h.opponent,'selectors':len(states),'raw_pose_bytes':len(block),
                        'deflate_pose_bytes':len(zlib.compress(block,9))})
        print(h.opponent,len(states),flush=True)
    distinct=sorted(set(patterns.values()))
    palette=bytes(v for p in read_fight_profiles(rom.prg) for v in p.masked)
    result={'scope':'pose-table storage inventory, no full-game coverage or runtime decode proof',
            'profiles':reports,'invalid_table_slots':failures,'referenced_chr_tiles':len(patterns),
            'distinct_chr_tiles':len(distinct),'raw_distinct_chr_bytes':len(distinct)*16,
            'deflate_distinct_chr_bytes':len(zlib.compress(b''.join(distinct),9)),
            'deflate_combined_pose_bytes':len(zlib.compress(b''.join(records),9)),
            'deflate_transposed_pose_bytes':len(zlib.compress(bytes(v for column in zip(*records) for v in column),9)),
            'deflate_distinct_transposed_pose_bytes':len(zlib.compress(bytes(v for column in zip(*sorted(unique_records)) for v in column),9)),
            'palette_bytes':len(palette),
            'not_included':['tile-address remapping tables','random-access block indices',
            'decompressor and renderer','background/Mac','gameplay-context relative poses']}
    out=ROOT/'build/opponent-gallery';out.mkdir(exist_ok=True)
    (out/'compact-capacity.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('profiles','invalid_table_slots')},indent=2))

if __name__=='__main__':main()
