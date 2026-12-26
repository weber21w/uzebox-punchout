"""Resident RGB-triplet rows sharing the existing crowd palette page.

Blue padding allows three triplet alignments. A row may shift either way
when the omitted edge pixels are blue; its adjusted origin preserves
every native pixel coordinate.
Codes 0..63 are private to the body; a selected 36-code block swaps as six six-cell color runs;
all other body codes must have a stable first RGB color across crowd profiles.
Each 22-byte record holds 21 triplet codes and a last pixel XORed with blue.
Giving the all-blue triplet code zero also makes the blue final byte zero,
allowing ordinary byte-overlap packing to share padding between rows.
"""
from collections import Counter, defaultdict


PHASES=(0,1,2,-1,-2)

class TripletCapacityError(AssertionError):
    def __init__(self,details,required,remaining=(),solver=None):
        super().__init__(details)
        self.required=Counter(required)
        self.remaining=tuple(remaining)
        self.solver=solver


def variants(row, blue):
    assert len(row)==64
    result=[]
    for phase in PHASES:
        shifted=[blue]*max(phase,0)+list(row[max(-phase,0):])
        shifted += [blue]*(66-len(shifted))
        result.append(tuple(bytes(shifted[i:i+3]) for i in range(0,66,3)))
    return tuple(result)


def palette_slots(fight,crowd,start=64,mutable_colors=None,mutable_counts=(6,6,6,6,6,6)):
    poses=crowd[8];profiles=crowd[10];base=512+poses*32+3840
    assert len(mutable_counts)==6 and sum(mutable_counts)==36 and min(mutable_counts)>0
    values=[color for color,n in zip(fight[48:54] if mutable_colors is None else mutable_colors,mutable_counts) for _ in range(n)]
    slots=defaultdict(list)
    for code in range(64,256):
        if start<=code<start+36:
            color=values[code-start]
        else:
            colors={crowd[base+p*896+704+code-64] for p in range(profiles)}
            if len(colors)!=1:continue
            color=next(iter(colors))
        slots[color].append(code)
    return slots


def build(fight,crowd,rows,align_blue=False,mutable_colors=None,fixed_phase_rows=(),mutable_counts=(6,6,6,6,6,6),private_first_colors=(),phase_limits=None,phase_optimizer=None):
    """Return row phases/codes and fixed body lookup tables; verify round trips."""
    blue=fight[48];rows=tuple(dict.fromkeys(rows))
    private_first_colors=tuple(private_first_colors)
    assert len(private_first_colors)<=64
    assert not (align_blue and private_first_colors and private_first_colors[0]!=blue)
    def available_slots(start):
        slots=palette_slots(fight,crowd,start,mutable_colors,mutable_counts)
        for code,color in enumerate(private_first_colors):slots[color].insert(0,code)
        return slots
    fixed_phase_rows=set(fixed_phase_rows)
    options=[tuple(v if (phase_limits is None or phase_limits.get(r,(-2,2))[0]<=p<=phase_limits.get(r,(-2,2))[1]) and
                   (not p or (r not in fixed_phase_rows and (r[-p:]==bytes([blue])*p if p>0 else r[:-p]==bytes([blue])*(-p)))) else None
                   for p,v in zip(PHASES,variants(r,blue))) for r in rows]
    required=Counter(t[0] for t in {t for opts in options for t in opts[0][:-1]})
    def initial_deficit(start):
        available=available_slots(start)
        return sum(max(0,n-len(available[color])) for color,n in required.items())
    starts=range(64,221)
    start=min(starts,key=lambda start:(initial_deficit(start),start))
    slots=available_slots(start)
    capacity={color:len(codes) for color,codes in slots.items()}
    phases=[0]*len(rows)
    usage=Counter(t for opts in options for t in opts[0][:-1])
    def score():
        first=Counter(t[0] for t,n in usage.items() if n)
        deficit=sum(max(0,n-capacity.get(color,0)) for color,n in first.items())
        return max(0,deficit-(64-len(private_first_colors)))*10000+sum(n>0 for n in usage.values()),deficit
    before=score()
    for iteration in range(8):
        changed=False
        for i,opts in enumerate(options):
            old=phases[i];usage.subtract(opts[old][:-1]);best=None
            for phase,triples in enumerate(opts):
                if triples is None:continue
                usage.update(triples[:-1]);candidate=score();usage.subtract(triples[:-1])
                key=(candidate[0],phase!=old,phase)
                if best is None or key<best[0]:best=(key,phase)
            phases[i]=best[1];usage.update(opts[phases[i]][:-1])
            changed |= phases[i]!=old
        if not changed:break
    solver_report=None
    if phase_optimizer and score()[1]>64-len(private_first_colors):
        candidate,solver_report=phase_optimizer(options,capacity,phases,64-len(private_first_colors),
            mutable_colors=list(fight[48:54] if mutable_colors is None else mutable_colors),mutable_counts=mutable_counts)
        previous=phases;previous_usage=usage;previous_score=score()
        old_colors=mutable_colors;old_slots=slots;old_capacity=capacity;old_start=start
        if solver_report.get('mutable_start') is not None:
            start=solver_report['mutable_start'];assert 64<=start<=220
        if solver_report.get('mutable_colors'):
            mutable_colors=solver_report['mutable_colors']
        if solver_report.get('mutable_colors') or start!=old_start:
            slots=available_slots(start)
            capacity={color:len(codes) for color,codes in slots.items()}
        phases=candidate;usage=Counter(t for opts,p in zip(options,phases) for t in opts[p][:-1])
        if score()>previous_score:
            phases=previous;usage=previous_usage;mutable_colors=old_colors;slots=old_slots;capacity=old_capacity;start=old_start
            solver_report['candidate_rejected']=True
    triples=sorted(t for t,n in usage.items() if n)
    mapping={};free=list(range(len(private_first_colors),64));remaining=[]
    if align_blue:
        blank=bytes([blue])*3;mapping[blank]=0
        if 0 in free:free.remove(0)
        if 0 in slots[blue]:slots[blue].remove(0)
    for triple in triples:
        if triple in mapping:continue
        available=slots[triple[0]]
        if available:mapping[triple]=available.pop(0)
        else:remaining.append(triple)
    if len(remaining)>len(free):
        raise TripletCapacityError((len(rows),len(triples),len(remaining),before,score()),
            Counter(t[0] for t in triples),remaining,solver_report)
    for triple,code in zip(remaining,free):mapping[triple]=code
    tables=[bytearray(256) for _ in range(3)]
    tables[0][:len(private_first_colors)]=bytes(private_first_colors)
    base=512+crowd[8]*32+3840
    tables[0][64:]=crowd[base+704:base+896]
    values=[color for color,n in zip(fight[48:54] if mutable_colors is None else mutable_colors,mutable_counts) for _ in range(n)]
    tables[0][start:start+36]=bytes(values)
    for triple,code in mapping.items():
        for channel,value in enumerate(triple):tables[channel][code]=value
    encoded={}
    for row,opts,phase in zip(rows,options,phases):
        record=bytes(mapping[t] for t in opts[phase][:-1])+bytes([opts[phase][-1][0]^blue])
        restored=bytes(tables[channel][code] for code in record[:-1] for channel in range(3))+bytes([record[-1]^blue])+bytes([blue])*2
        phase=PHASES[phase]
        canvas=bytearray([blue])*192;expected=bytearray(canvas)
        canvas[64-phase:128-phase]=restored[:64];expected[64:128]=row
        assert canvas==expected
        assert restored[64:]==bytes([blue])*2
        encoded[row]=(phase,record)
    return encoded,tuple(map(bytes,tables)),dict(unique_triplets=len(triples),
        mutable_start=start,blue_code=mapping[bytes([blue])*3],initial_score=before,final_score=score(),phase_counts=dict(Counter(PHASES[p] for p in phases)),
        iterations=iteration+1,mutable_colors=list(fight[48:54] if mutable_colors is None else mutable_colors),phase_solver=solver_report,private_first_colors=list(private_first_colors))
