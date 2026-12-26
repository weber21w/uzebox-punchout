"""Build and validate compact RGB-triplet lookup tables for an intro palette."""
def build(colors):
    values=sorted(set(b''.join(colors)))
    assert len(values)<=16,('RGB color count',len(values))
    assert len(colors)<=256,('triplet count',len(colors))
    # A different assignment of the compact color IDs can remove fragmentation
    # in the 256-entry table. This costs build time only, never AVR instructions.
    import random
    randomizer=random.Random(0)
    for attempt in range(256):
        ids=list(range(len(values))) if not attempt else randomizer.sample(range(16),len(values))
        mapping=dict(zip(values,ids));buckets={i:[] for i in range(64)}
        for index,(a,b,c) in enumerate(colors):
            buckets[(mapping[c]<<2)|(mapping[a]>>2)].append((mapping[a]|(mapping[b]<<4),index))
        occupied=set();displacements=bytearray(64);table=bytearray(256);placed=True
        for bucket,entries in sorted(buckets.items(),key=lambda item:-len(item[1])):
            for displacement in range(256):
                slots={(key+displacement)&255 for key,index in entries}
                if len(slots)==len(entries) and not slots&occupied:break
            else:placed=False;break
            occupied|=slots;displacements[bucket]=displacement
            for key,index in entries:table[(key+displacement)&255]=index
        if placed:break
    else:raise AssertionError('lookup placement failed after 256 assignments')
    for index,(a,b,c) in enumerate(colors):
        bucket=(mapping[c]<<2)|(mapping[a]>>2)
        assert table[((mapping[a]|(mapping[b]<<4))+displacements[bucket])&255]==index
    return bytes(mapping.get(i,0) for i in range(256)),bytes(displacements+table)

if __name__=='__main__':
    from pathlib import Path
    import sys,json
    W=Path(__file__).resolve().parent
    R=W.parent if W.name=='tools' else Path('C:/uzebox-master/demos/PunchOut')
    sys.path.insert(0,str(R/'tools'))
    import capture_bout_intros as ci
    report=[]
    for match in range(14):
        frames=ci.capture(match)['frames'][:-1]
        colors=sorted({raw[i:i+3] for t,raw in frames for i in range(0,80*240,3)})
        row=dict(match=match,rgb_colors=len(set(b''.join(colors))),triplets=len(colors))
        try:
            rgb,lookup=build(colors);row.update(fits=True,lookup_bytes=len(rgb)+len(lookup))
        except AssertionError as e:row.update(fits=False,reason=str(e))
        report.append(row);print(row,flush=True)
    out=R/'default/upper-atlas-prototype' if W.name=='tools' else W/'upper-atlas-build'
    out.mkdir(exist_ok=True)
    (out/'lookup-roster.json').write_text(json.dumps(dict(results=report,
        limitation='Host lookup validation for captured upper pixels only; AVR renderer tested separately.'),indent=2)+'\n')
