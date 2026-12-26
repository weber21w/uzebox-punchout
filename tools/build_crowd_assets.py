"""Lossless per-pose crowd lookup profiles for the live 256-KiB renderer.

Profiles cover every integer vertical/horizontal position in the validated
atlas range. Pixel data remains in the resident fight atlas. Only clean crowd
indices and small perfect lookup tables are added; no rendered movie frames.
"""
from pathlib import Path
import argparse,hashlib,json,struct,random
import numpy as np
R=Path(__file__).resolve().parents[1];P=R/'default/playable';O=R/'default/crowd-playable'
BANDS=32;PROFILE_BYTES=896


def announcement_palette_cells():
    # The opponent slot also draws KO/TKO bubbles and GET UP! with indices
    # 12..15. The body raster swaps each byte too: protect both orders.
    effects=(P/'effects.bin').read_bytes()[19024-12288:22352-12288]
    codes=set(effects);codes|={((v&15)<<4)|(v>>4) for v in list(codes)}
    colors={12:0,13:255,14:183,15:23}
    return {code-64:colors[code>>4] for code in codes if code>=64}

def descriptors(data,height):
    at=0;planes=[]
    for _ in range(3):
        values=[]
        while len(values)<height:
            token=data[at];at+=1
            if token&128:
                distance=data[at];at+=1
                for _ in range((token&127)+3):values.append(values[-distance])
            else:values+=data[at:at+token];at+=token
        assert len(values)==height
        total=0;plane=[]
        for v in values:total=(total+v)&255;plane.append(total)
        planes.append(plane)
    assert at==len(data)
    return list(zip(*planes))

def perfect_lookup(entries):
    # Fixed atlas color indices need no per-byte remapping on AVR. Splitting
    # six bucket bits from eight slot bits keeps the lookup in 320 bytes.
    buckets=[[] for _ in range(64)]
    for key,code in entries.items():
        a,b,c=key>>8,(key>>4)&15,key&15
        buckets[(c<<2)|(a>>2)].append((a|(b<<4),code))
    rng=random.Random(0xc04d)
    for attempt in range(2048):
        used=set();disp=bytearray(64);table=bytearray([255])*256;placed=True
        order=list(enumerate(buckets));rng.shuffle(order)
        order.sort(key=lambda x:-len(x[1]))
        for bucket,items in order:
            if not items:continue
            shifts=list(range(256))
            if attempt:rng.shuffle(shifts)
            for shift in shifts:
                slots={(key+shift)&255 for key,_ in items}
                if len(slots)==len(items) and not slots&used:break
            else:placed=False;break
            used|=slots;disp[bucket]=shift
            for key,code in items:table[(key+shift)&255]=code
        if placed:break
    else:raise ValueError(('Lookup does not fit',len(entries)))
    for key,code in entries.items():
        a,b,c=key>>8,(key>>4)&15,key&15
        assert table[((a|(b<<4))+disp[(c<<2)|(a>>2)])&255]==code
    return disp+table

def build(match):
    O.mkdir(exist_ok=True);pf=(P/f'PF{match:02}.DAT').read_bytes()
    lookup=[bytes(t) for t in json.loads((P/'ring-spi-report.json').read_text())['lookup']]
    native={rgb:i for i,rgb in enumerate(lookup)}
    raw=(P/f'ring-spi-{match:02}.bin').read_bytes()
    hud_colors=set(json.loads((P/'ring-spi-report.json').read_text())['hud_colors'][:4])
    ring_colors={c for v in raw[:6400] for c in lookup[v]}|hud_colors
    fixed={i for i,t in enumerate(lookup) if set(t)<=ring_colors}
    announcement=announcement_palette_cells()
    assert not fixed&announcement.keys()
    reserved_codes=fixed|announcement.keys()
    clean=b''.join(lookup[v] for v in raw[48*80:80*80])
    colors=list(pf[48:54]);ids={}
    for i,c in enumerate(colors):ids.setdefault(c,i)
    for c in sorted(set(clean)-set(ids)):ids[c]=len(colors);colors.append(c)
    assert len(colors)<=16
    background=np.array([ids[c] for c in clean],dtype=np.uint16).reshape(32,240)
    rgb=lambda k:bytes((colors[k>>8],colors[(k>>4)&15],colors[k&15]))
    height=pf[12];poses=struct.unpack_from('<H',pf,10)[0]
    descriptor_base=struct.unpack_from('<I',pf,32)[0]-32768
    xmin,xmax=struct.unpack_from('<bb',pf,16);xs=np.arange(xmin,xmax+1,dtype=np.int16)
    groups=[set()];new_groups=[set()];reserved=[set(reserved_codes)];profile_map=bytearray(poses*BANDS)
    pose_bounds=bytearray(poses*2)
    row_cache={};cases=0;largest=0;requirements=[]
    fixed_triples={bytes(lookup[i]) for i in fixed}
    def assign_guard(triples):
        remaining=set(triples);assigned={}
        for code,color in sorted(announcement.items()):
            matches=sorted(t for t in remaining if t[2]==color)
            if matches:
                assigned[matches[0]]=code;remaining.remove(matches[0])
        return assigned,remaining
    def unguarded(triples):return len(assign_guard(triples)[1])
    def row_keys(address,row_x,y):
        key=(address,row_x,y)
        if key in row_cache:return row_cache[key]
        packed=pf[address-32768:address-32768+32];assert len(packed)==32
        sprite=np.array([v for b in packed for v in (b>>4,b&15)],dtype=np.uint16)
        if not np.any(sprite):row_cache[key]=set();return row_cache[key]
        shifts=xs
        frame=np.tile(background[y-48],(len(shifts),1))
        positions=shifts[:,None]+row_x+np.arange(64,dtype=np.int16)[None,:]
        mask=(sprite[None,:]!=0)&(positions>=0)&(positions<240)
        rr,cc=np.nonzero(mask);frame[rr,positions[rr,cc]]=sprite[cc]
        keys=(frame[:,0::3]<<8)|(frame[:,1::3]<<4)|frame[:,2::3]
        result=set(map(int,np.unique(keys)));row_cache[key]=result;return result
    for pose in range(poses):
        offset,count=struct.unpack_from('<HH',pf,320+pose*4)
        assert count<=448,'Fight descriptor exceeds po_lines scratch'
        # Crowd rows are decoded here on the host; the live crowd renderer
        # reads pretrimmed ready rows and no longer uses the old 272-byte limit.
        rows=descriptors(pf[descriptor_base+offset:descriptor_base+offset+count],height)
        rows=[(lo+256*hi+((flags>>7)<<16),(flags&127)+24) for lo,hi,flags in rows]
        opaque=[y for y,(address,_) in enumerate(rows) if any(pf[address-32768:address-32768+32])]
        pose_bounds[pose*2:pose*2+2]=bytes((min(opaque),max(opaque)+1)) if opaque else bytes(2)
        for band in range(BANDS):
            keys=set()
            for top in range(max(48-height+1,band*8-128),min(80,band*8-120)):
                for y in range(max(48,top),min(80,top+height)):
                    address,row_x=rows[y-top];keys|=row_keys(address,row_x,y)
                cases+=len(xs)
            triples={rgb(k) for k in keys};extra=triples-fixed_triples
            occupied=reserved_codes
            largest=max(largest,len(extra))
            assert unguarded(extra)+len(occupied)<=192,(match,pose,band,'palette overflow',len(extra),len(occupied))
            requirements.append((pose*BANDS+band,keys,extra))
    for position,keys,extra in sorted(requirements,key=lambda item:(-unguarded(item[2]),item[0])):
        options=[(len(extra-new_groups[i]),i) for i in range(len(groups)) if unguarded(extra|new_groups[i])+len(reserved_codes)<=192]
        if options:_,index=min(options)
        else:index=len(groups);groups.append(set());new_groups.append(set());reserved.append(set(reserved_codes))
        groups[index]|=keys;new_groups[index]|=extra;profile_map[position]=index
    profiles=bytearray()
    for keys,extra,occupied in zip(groups,new_groups,reserved):
        protected,extra=assign_guard(extra)
        extra=sorted(extra);free=sorted(set(range(192))-occupied)
        indices=dict(native);indices.update(protected);indices.update(zip(extra,free))
        entries={k:indices[rgb(k)] for k in keys}
        encoded=perfect_lookup(entries)
        palette=lookup+[bytes(3)]*(192-len(lookup))
        for code,color in announcement.items():palette[code]=bytes((0,0,color))
        for value,code in protected.items():palette[code]=value
        for value,code in zip(extra,free):palette[code]=value
        assert all(palette[i]==lookup[i] for i in fixed)
        encoded+=bytes(palette[i][column] for column in range(3) for i in range(192))
        assert len(encoded)==PROFILE_BYTES;profiles+=encoded
        for k in keys:
            code=entries[k];actual=palette[code]
            assert actual==rgb(k)
    output=bytearray(512);output[:4]=b'PCR1'
    output[8:12]=bytes((poses,height,len(groups),len(colors)))
    output[16:16+len(colors)]=bytes(colors)
    output[64:64+len(pose_bounds)]=pose_bounds
    output+=profile_map
    indices=background.reshape(-1).astype(np.uint8)
    output+=bytes((int(indices[i])<<4)|int(indices[i+1]) for i in range(0,len(indices),2))
    output+=profiles
    initializer=R/f'build/match-initializers/init-{match:02}.bin'
    if initializer.exists():
        struct.pack_into('<H',output,32,len(output));output+=initializer.read_bytes()
    output+=bytes((-len(output))%512)
    struct.pack_into('<I',output,4,len(output))
    assert len(output)<=65536
    entrances=json.loads((P/'resident-entrances.json').read_text())
    from compact_bout_intros import crowd_tail_capacity
    assert len(output)<=crowd_tail_capacity(match),(match,'intro tail capacity',len(output),crowd_tail_capacity(match))
    (O/f'CW{match:02}.DAT').write_bytes(output)
    report=dict(match=match,bytes=len(output),initializer_bytes=initializer.stat().st_size if initializer.exists() else 0,profiles=len(groups),profile_bytes=PROFILE_BYTES,
        covered_position_cases=cases,maximum_new_triplets=largest,triplet_capacity=192,
        all_x_values=[xmin,xmax],all_intersecting_y_values=[48-height+1,79],
        colors=len(colors),sprite_pixels_reused=True,rendered_frames_stored=0,
        source_fight_sha256=hashlib.sha256(pf).hexdigest())
    (O/f'crowd-{match:02}.json').write_text(json.dumps(report,indent=2));print(report,flush=True)
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('matches',nargs='*',type=int)
    parser.add_argument('--output',type=Path,default=O)
    args=parser.parse_args();O=args.output;reports=[build(i) for i in args.matches or range(14)]
    (O/'crowd-assets.json').write_text(json.dumps(reports,indent=2))
