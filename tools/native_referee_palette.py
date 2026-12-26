"""Exact referee source options under the real crowd/body shared-red ABI.

Offline only. Search varies blue padding for new rows and, when necessary,
the existing six six-cell body runs. No opaque pixel is dropped or recolored.
Old row/ID semantics are data constraints, not sampled visual approximations.
"""
from collections import Counter
from itertools import permutations
import json,random,struct
from pathlib import Path
from pack_native_packet_rows import restore


def resident(path,match):
    image=(path/f'fight-{match:02}.bin').read_bytes();layout=json.loads((path/f'fight-{match:02}.json').read_text())
    packet=bytearray(layout['packed_records']['bytes'])
    for s in layout['packed_records']['segments']:packet[s['logical']:s['logical']+s['bytes']]=image[s['address']:s['address']+s['bytes']]
    records=[restore(packet,i) for i in range(layout['packed_records']['records'])]
    normal=image[31744:32512];tired=bytearray(normal)
    patch=next(r for r in layout['regions'] if r['name']=='tired_palette_patch');at=patch['address']
    for i in range(struct.unpack_from('<H',image,at)[0]):
        cell=struct.unpack_from('<H',image,at+2+i*2)[0];assert tired[cell]==0;tired[cell]=134
    r=next(r for r in layout['regions'] if r['name']=='crowd_native');crowd=image[r['address']:r['address']+r['bytes']]
    base=512+crowd[8]*32+3840
    profiles=[crowd[base+p*896:base+(p+1)*896] for p in range(crowd[10])];assert all(len(p)==896 for p in profiles)
    pairs={c:bytes(normal[ch*256+c] for ch in range(3))+bytes(tired[ch*256+c] for ch in range(3)) for c in range(256)}
    used=Counter(c for record in records for c in record[:21]);start=image[31552]
    common={}
    for c in range(64,256):
        reds={p[704+c-64] for p in profiles}
        if len(reds)==1:common[c]=next(iter(reds))
    # Current used rows already obey the crowd/body palette protocol. Check
    # both modes, not only the stored normal lookup table.
    for group in range(6):
        at=start+group*6
        assert len(set(normal[at:at+6]))==len(set(tired[at:at+6]))==1
    for c in used:
        if c<64:continue
        actual=(normal[c],tired[c]) if start<=c<start+36 else (common.get(c),)*2
        assert (pairs[c][0],pairs[c][3])==actual,(match,c,'old source violates shared red')
    return dict(image=image,layout=layout,packet=bytes(packet),records=records,normal=normal,tired=bytes(tired),
        pairs=pairs,used=used,profiles=profiles,common=common,start=start,blue=image[32816])


def options(models,blue):
    result=[]
    for row in models:
        entries=[]
        for reduction in range(3):
            pad=64-row['span']-reduction;assert pad>=0
            pixels=bytearray([blue]*64)
            for x,color in row['points']:pixels[pad+x-row['left']]=color
            triplets=frozenset(bytes(pixels[x:x+3])*2 for x in range(0,63,3))
            entries.append(dict(pad=pad,x=row['left']-pad,pixels=bytes(pixels),words=triplets))
        result.append(entries)
    return result


def extension_capacity(data):
    fixed=Counter();flex=[];codes_by_red={}
    for c in set(range(1,256))-set(data['used'])-{240,241}:
        if 5<=c<64:flex.append(c);continue
        if c<5 or data['start']<=c<data['start']+36:
            value=data['normal'][c] if data['normal'][c]==data['tired'][c] else None
        else:value=data['common'].get(c)
        if value is not None:
            fixed[value]+=1;codes_by_red[c]=value
    reused={data['pairs'][c] for c in data['used'] if data['pairs'][c][:3]==data['pairs'][c][3:]}
    return fixed,len(flex),reused,codes_by_red,sorted(flex)


def search(data,opts,mode='extend',attempts=512):
    rng=random.Random(0x4697502+data['image'][31232+4]);fixed,flex,reused,_,_=extension_capacity(data)
    old_words=set(data['pairs'][c] for c in data['used']);blank=bytes([data['blue']])*6
    score_cache={}
    def evaluate(phases):
        key=tuple(phases)
        if key in score_cache:return score_cache[key]
        words=set().union(*(row[p]['words'] for row,p in zip(opts,phases)))
        if mode=='extend':
            words-=reused;counts=Counter(w[0] for w in words)
            needed=sum(max(0,n-fixed[c]) for c,n in counts.items());value=(max(0,needed-flex),needed,len(words))
            details=dict(private_needed=needed,private_available=flex)
        else:
            words|=old_words;words.discard(blank);counts=Counter((w[0],w[3]) for w in words)
            best=None
            for start in (data['start'],):
                capacity=Counter((data['pairs'][c][0],data['pairs'][c][3]) for c in range(1,5))
                capacity.update((r,r) for c,r in data['common'].items() if c not in (240,241) and not start<=c<start+36)
                selected=[]
                for _ in range(6):
                    pairs=sorted(counts)
                    pair=max(pairs,key=lambda c:(min(6,max(0,counts[c]-capacity[c])),-c[0],-c[1]))
                    selected.append(pair);capacity[pair]+=6
                needed=sum(max(0,n-capacity[c]) for c,n in counts.items())
                candidate=(max(0,needed-59),needed,len(words),start,tuple(selected))
                if best is None or candidate<best:best=candidate
            value=best[:3];details=dict(private_needed=best[1],private_available=59,start=best[3],mutable_pairs=list(best[4]))
        result=(value,details);score_cache[key]=result;return result
    best=None
    for attempt in range(attempts):
        phases=[attempt]*len(opts) if attempt<3 else [rng.randrange(3) for _ in opts]
        for iteration in range(12):
            changed=False;order=list(range(len(opts)));rng.shuffle(order)
            for i in order:
                old=phases[i];choices=[]
                for p in range(3):
                    phases[i]=p;sc,_=evaluate(phases);choices.append((sc,p!=old,p))
                _,_,phases[i]=min(choices);changed|=phases[i]!=old
            if not changed:break
        sc,details=evaluate(phases);candidate=(sc,sum(phases),tuple(phases))
        if best is None or candidate<best[0]:best=(candidate,list(phases),dict(details,attempt=attempt,iterations=iteration+1))
        if sc[0]==0:break
    return dict(feasible=best[0][0][0]==0,score=list(best[0][0]),phases=best[1],mode=mode,**best[2])


def solve_milp(data,opts,time_limit=60):
    """Exact small offline packing model; SciPy is an optional build tool."""
    import numpy as np
    from scipy.optimize import Bounds,LinearConstraint,milp
    from scipy.sparse import coo_array
    old=set(data['pairs'][c] for c in data['used']);old.discard(bytes([data['blue']])*6)
    extra=sorted(set().union(*(opt['words'] for row in opts for opt in row))-old-{bytes([data['blue']])*6})
    colors=sorted({(w[0],w[3]) for w in old|set(extra)})
    x_count=len(opts)*3;y_start=x_count;run_start=y_start+len(extra);deficit_start=run_start+len(colors);variables=deficit_start+len(colors)
    extra_index={word:y_start+i for i,word in enumerate(extra)}
    color_index={color:i for i,color in enumerate(colors)}
    row_index=[];column_index=[];values=[];lower=[];upper=[]
    def constraint(items,lo,hi):
        index=len(lower)
        for col,value in items.items():row_index.append(index);column_index.append(col);values.append(value)
        lower.append(lo);upper.append(hi)
    for i,row in enumerate(opts):
        constraint({i*3+p:1 for p in range(3)},1,1)
        for p,opt in enumerate(row):
            for word in opt['words']:
                if word in extra_index:constraint({i*3+p:1,extra_index[word]:-1},-np.inf,0)
    start=data['start'];capacity=Counter((data['pairs'][c][0],data['pairs'][c][3]) for c in range(1,5))
    capacity.update((r,r) for c,r in data['common'].items() if c not in (240,241) and not start<=c<start+36)
    old_counts=Counter((w[0],w[3]) for w in old)
    for color,index in color_index.items():
        items={y_start+i:1 for i,word in enumerate(extra) if (word[0],word[3])==color}
        items[run_start+index]=-6;items[deficit_start+index]=-1
        constraint(items,-np.inf,capacity[color]-old_counts[color])
    constraint({run_start+i:1 for i in range(len(colors))},6,6)
    matrix=coo_array((np.array(values,dtype=float),(np.array(row_index,dtype=np.int32),np.array(column_index,dtype=np.int32))),shape=(len(lower),variables)).tocsc()
    objective=np.zeros(variables);objective[deficit_start:]=1
    hi=np.ones(variables);hi[run_start:deficit_start]=6;hi[deficit_start:]=256
    answer=milp(objective,integrality=np.ones(variables),bounds=Bounds(np.zeros(variables),hi),
        constraints=LinearConstraint(matrix,np.array(lower),np.array(upper)),options={'time_limit':time_limit,'mip_rel_gap':0})
    assert answer.x is not None,answer.message
    phases=[max(range(3),key=lambda p:answer.x[i*3+p]) for i in range(len(opts))]
    selected=[]
    for color,index in color_index.items():selected.extend([color]*round(answer.x[run_start+index]))
    assert len(selected)==6
    words=old|set().union(*(row[p]['words'] for row,p in zip(opts,phases)));words.discard(bytes([data['blue']])*6)
    actual=Counter((w[0],w[3]) for w in words);cap=Counter(capacity);cap.update(c for color in selected for c in [color]*6)
    needed=sum(max(0,n-cap[c]) for c,n in actual.items())
    return dict(feasible=needed<=59,mode='recode',method='scipy_HiGHS_MILP',solver_status=int(answer.status),
        solver_message=answer.message,proven_optimal=answer.status==0,private_needed=needed,private_available=59,
        solver_objective=float(answer.fun),solver_lower_bound=float(answer.mip_dual_bound),
        phases=phases,start=start,mutable_pairs=selected,required_words=len(words)+1)
