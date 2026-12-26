#!/usr/bin/env python3
"""Move scarce first-channel Mac green into spare 77-clock drawing slots.

Works on an existing complete geometry catalog. Semantic pixels distinguish
Mac colors from foreground colors, so the normal and tired images both stay
identical. No observation, pose or opponent frame is removed.
"""
import argparse,hashlib,itertools,json
from collections import Counter
from pathlib import Path
from probe_native_mac_dual_geometry import minimum
from test_native_mac_composite_rows import program_for
from build_native_mac_catalog import unpack_functions
from test_native_mac_composite_rows import REGS

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--geometry',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--private-triplets',type=Path,help='Palette failure report identifying scarce RGB words')
    p.add_argument('--triplet-limit',type=int,default=3)
    p.add_argument('--skip-green',action='store_true',help='Move only selected complete rare triplets')
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    functions=json.loads((a.geometry/'functions.json').read_text())
    original_functions=list(functions);recipes=json.loads((a.geometry/'recipes.json').read_text())
    fragments=json.loads((a.geometry/'spi-rows.json').read_text())
    lookup={tuple(f['ops']):i for i,f in enumerate(functions)}
    legacy={v:i for i,v in enumerate(unpack_functions(ROOT/'build/triplet-mac-victory-fixed/mac_rows.inc'))}
    new_fragments=[];fragment_ids={};moved=changed=0
    def identify(points):
        left,ops,clocks=program_for(points);key=tuple(ops)
        if key not in lookup:
            simple=tuple(sorted(f' std Y+{x-left},r{REGS[c]}' for x,c,l in points)) if all(not l for x,c,l in points) else None
            lookup[key]=len(functions);functions.append(dict(points=[[x-left,c,l] for x,c,l in points],
                ops=ops,minimum_clocks=clocks,legacy_row=legacy.get(simple) if simple is not None else None))
        return lookup[key],left
    def semantic(parts,token,x):
        pixels={x-8+i:v for i,v in enumerate(token) if v}
        for part in parts:
            for at,color,flag in part:
                value=256+color if flag else (0,114,255,183,23).index(color)+1
                assert at not in pixels,('Overlapping drawing channels',at)
                pixels[at]=value
        return pixels
    # Materialize recipes before editing any catalog. Each channel retains its
    # semantic color, including foreground black versus tired Mac black.
    records=[]
    for r in recipes:
        if r['spi'] is None:continue
        old_index,x=r['spi'];original=fragments[old_index]
        parts=[[(left+at,color,flag) for at,color,flag in original_functions[fid]['points']] for fid,left in r['entries']]
        records.append(dict(recipe=r,original=original,parts=parts,token=list(original['pixels']),x=x,
            before=semantic(parts,original['pixels'],x),changed=False,green=0))
    def place(parts,points):
        best=None
        for assignments in itertools.product(range(len(parts)),repeat=len(points)):
            candidate=[list(part) for part in parts]
            for actor,point in zip(assignments,points):candidate[actor].append(point)
            total=minimum([p for part in candidate for p in part])
            if total>77:continue
            dual=len(candidate)==2 and all(candidate) and sum(minimum(part) for part in candidate)+12<=77
            key=(not dual,total,sum(minimum(part) for part in candidate),assignments)
            if best is None or key<best[0]:best=(key,candidate)
        return best[1] if best else None
    for record in records:
        r=record['recipe'];original=record['original'];token=record['token'];x=record['x'];parts=record['parts'];count=0
        for index in (() if a.skip_green else range(0,63,3)):
            if token[index]!=2:continue
            candidate=place(parts,[(x-8+index,114,0)])
            if candidate is None:continue
            parts=candidate;token[index]=0;count+=1
        record.update(parts=parts,green=count,changed=bool(count))
    words_moved=[]
    if a.private_triplets:
        report=json.loads(a.private_triplets.read_text())
        case=report['cases'][0];match=case['match'];scarce={tuple(t) for t in case['remaining_triplets']}
        ordinary={216,10,22,95,175,255}
        occurrences={}
        for i,record in enumerate(records):
            if record['original']['match'] not in (-1,match):continue
            for at in range(0,63,3):
                token=record['token'][at:at+3]
                rgb=tuple(216 if not v else v-256 if v>=256 else (0,114,255,183,23)[v-1] for v in token)
                if rgb in scarce and not all(c in ordinary for c in rgb):
                    occurrences.setdefault(rgb,{}).setdefault(i,[]).append(at)
        for word,where in sorted(occurrences.items(),key=lambda pair:(sum(map(len,pair[1].values())),pair[0])):
            candidates={}
            for i,positions in where.items():
                record=records[i];points=[]
                for at in positions:
                    for channel,v in enumerate(record['token'][at:at+3]):
                        if v:points.append((record['x']-8+at+channel,v-256 if v>=256 else (0,114,255,183,23)[v-1],int(v>=256)))
                # Whole words contain at most three pixels per occurrence;
                # avoid exponential assignment for repeated words in one row.
                candidate=None
                for actor in range(len(record['parts'])):
                    parts=[list(part) for part in record['parts']];parts[actor].extend(points)
                    if minimum([p for part in parts for p in part])<=77:candidate=parts;break
                if candidate is None:break
                candidates[i]=candidate
            else:
                for i,positions in where.items():
                    record=records[i];record.update(parts=candidates[i],changed=True)
                    for at in positions:record['token'][at:at+3]=[0,0,0]
                words_moved.append(dict(rgb=list(word),occurrences=sum(map(len,where.values()))))
                if len(words_moved)>=a.triplet_limit:break
    for record in records:
        r=record['recipe'];original=record['original'];token=record['token'];x=record['x'];parts=record['parts'];count=record['green']
        assert semantic(parts,token,x)==record['before'],'Changed normal/tired semantic pixels'
        if record['changed']:
            changed+=1;moved+=count
            if len(parts)==2 and all(parts) and sum(minimum(part) for part in parts)+12<=77:
                r['mode']='dual';r['entries']=[identify(part) for part in parts]
                r['minimum_clocks']=sum(minimum(part) for part in parts)+12
            else:
                points=[p for part in parts for p in part]
                r['mode']='composite' if len(parts)==2 else 'single';r['entries']=[identify(points)]
                r['minimum_clocks']=minimum(points)
        tag=original['match'] if any(v>=256 for v in token) else -1
        key=(tag,tuple(token))
        if key not in fragment_ids:
            fragment_ids[key]=len(new_fragments)
            new_fragments.append(dict(match=tag,pixels=token,fixed_phase=False))
        fid=fragment_ids[key]
        new_fragments[fid]['fixed_phase'] |= record['changed'] or original.get('fixed_phase',False)
        r['spi']=[fid,x]
    for name in ('contexts.json',): (out/name).write_bytes((a.geometry/name).read_bytes())
    (out/'functions.json').write_text(json.dumps(functions)+'\n')
    (out/'recipes.json').write_text(json.dumps(recipes)+'\n')
    (out/'spi-rows.json').write_text(json.dumps(new_fragments)+'\n')
    old=json.loads((a.geometry/'validation.json').read_text())
    active={fid for r in recipes for fid,left in r['entries']}
    report=dict(old,source_geometry=str(a.geometry.resolve()),
        source_geometry_sha256=hashlib.sha256((a.geometry/'validation.json').read_bytes()).hexdigest(),
        tool_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        first_green_pixels_compiled=moved,recipes_changed=changed,triplets_compiled=words_moved,
        source_files_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(a.geometry.glob('*.json'))},
        mode_counts=dict(Counter(r['mode'] for r in recipes)),active_functions=len(active),
        reused_legacy_functions=sum(functions[i]['legacy_row'] is not None for i in active),
        new_functions=sum(functions[i]['legacy_row'] is None for i in active),
        raw_opaque_stores=sum(len(functions[i]['points']) for i in active),
        functions=len(functions),spi_fragments=len(new_fragments),semantic_pixels_exact=True,
        maximum_minimum_clocks=max(r['minimum_clocks'] for r in recipes))
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_bindings','failures')},indent=2))


if __name__=='__main__':main()
