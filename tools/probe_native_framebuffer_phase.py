#!/usr/bin/env python3
"""Fit lossless full-width triplets by selecting a grid phase per pixel row.

Each row includes eight blue pixels at each edge. A phase byte chooses zero,
one or two leading blue pixels, followed by80 triplet codes, with trailing
padding clipped. Normal/tired use one semantic alphabet and separate tables.
This is an offline feasibility certificate, not a game/frame pacing proof.
"""
import argparse,hashlib,json,random
from collections import Counter
from pathlib import Path


def options(raw,blue):
    assert len(raw)==448
    pixels=[(blue,blue)]*8+list(zip(raw[:224],raw[224:]))+[(blue,blue)]*10
    return [tuple(zip(pixels[p:p+240:3],pixels[p+1:p+240:3],pixels[p+2:p+240:3])) for p in range(3)]


def choose(groups,seed):
    rng=random.Random(seed);order=list(range(len(groups)));rng.shuffle(order)
    order.sort(key=lambda i:-min(map(len,groups[i])))
    use=Counter();selected=[0]*len(groups)
    for i in order:
        selected[i]=min(range(len(groups[i])),key=lambda j:(len(groups[i][j]-use.keys()),len(groups[i][j]),j));use.update(groups[i][selected[i]])
    for iteration in range(12):
        moved=0;rng.shuffle(order)
        for i in order:
            previous=selected[i];old=groups[i][previous]
            for c in old:
                use[c]-=1
                if not use[c]:del use[c]
            j=min(range(len(groups[i])),key=lambda j:(len(groups[i][j]-use.keys()),j!=previous,len(groups[i][j]),j))
            selected[i]=j;use.update(groups[i][j]);moved+=j!=previous
        if not moved:break
    return set(use)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--matches',type=int,nargs='+',default=list(range(14)));args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    source=json.loads(bind(args.source/'validation.json'));assert source['passed']
    for file,h in source['source_bindings'].items():assert hashlib.sha256(bind(Path(file))).hexdigest()==h
    cases=[]
    for match in args.matches:
        case=source['cases'][match];blue=case['blue'];raw=bind(args.source/f'paired-rows-{match:02}.bin');assert len(raw)%448==0
        rows=[raw[i:i+448] for i in range(0,len(raw),448)];group_set=set()
        for row in rows:
            choices={frozenset(x) for x in options(row,blue)}
            choices={c for c in choices if not any(other<c for other in choices)}
            group_set.add(tuple(sorted(choices,key=lambda c:(len(c),sorted(c)))))
        groups=sorted(group_set,key=lambda g:[sorted(c) for c in g]);best=None
        for seed in range(16):
            selected=choose(groups,0x4694700+seed)
            if best is None or len(selected)<len(best):best=selected
            if len(best)<=256:break
        assert best is not None
        fits=len(best)<=256;checked=0
        if fits:
            alphabet=sorted(best);code={t:i for i,t in enumerate(alphabet)};packets=bytearray()
            for row in rows:
                choices=options(row,blue);phase=next(i for i,x in enumerate(choices) if all(t in code for t in x))
                packet=bytes((phase,))+bytes(code[t] for t in choices[phase]);assert len(packet)==81
                restored=[(blue,blue)]*phase+[v for c in packet[1:] for v in alphabet[c]];restored=restored[:240]
                target=[(blue,blue)]*8+list(zip(row[:224],row[224:]))+[(blue,blue)]*8
                assert restored==target
                packets+=packet;checked+=1
            (out/f'rows-{match:02}.bin').write_bytes(packets);bind(out/f'rows-{match:02}.bin')
            (out/f'palette-{match:02}.json').write_text(json.dumps(alphabet)+'\n');bind(out/f'palette-{match:02}.json')
        item=dict(match=match,unique_rows=len(rows),constraint_groups=len(groups),union_triplets=case['semantic_triplets'],selected_triplets=len(best),fits_256=fits,rows_roundtripped=checked,encoded_row_bytes=81,semantic_normal_tired_colors_preserved=True,global_optimum_proven=False)
        cases.append(item);print(json.dumps(item),flush=True)
    bind(Path(__file__))
    report=dict(passed=True,probe_only=True,runtime_integrated=False,ship_eligible=False,all_selected_rows_fit=all(c['fits_256'] for c in cases),framebuffer_RAM_verified=False,scanline_CPU_verified=False,whole_bout_pacing_verified=False,full_native_foreground_verified=False,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
