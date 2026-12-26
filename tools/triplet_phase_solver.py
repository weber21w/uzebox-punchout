"""Optional offline MILP packing search; never used by cartridge/runtime builds.

Only row alignments vary. The codec independently round-trips every selected
record. SciPy/HiGHS is optional and imported only when this search is requested.
"""
from collections import Counter


def solve(options,capacity,initial,free_slots=59,time_limit=30,*,mutable_colors=None,mutable_counts=(6,)*6,joint_palette=False):
    def score(usage):
        first=Counter(t[0] for t,n in usage.items() if n>0)
        deficit=sum(max(0,n-capacity.get(c,0)) for c,n in first.items())
        return max(0,deficit-free_slots)*10000+sum(n>0 for n in usage.values()),deficit
    best=list(initial);best_score=score(Counter(t for opts,p in zip(options,best) for t in opts[p][:-1]))
    for preferred in (None,1,2,3,4):
        phases=list(initial) if preferred is None else [preferred if opts[preferred] is not None else 0 for opts in options]
        usage=Counter(t for opts,p in zip(options,phases) for t in opts[p][:-1])
        for iteration in range(8):
            changed=False
            for i,opts in enumerate(options):
                old=phases[i];usage.subtract(opts[old][:-1]);choice=None
                for phase,triples in enumerate(opts):
                    if triples is None:continue
                    usage.update(triples[:-1]);key=(score(usage)[0],phase!=old,phase);usage.subtract(triples[:-1])
                    if choice is None or key<choice[0]:choice=(key,phase)
                phases[i]=choice[1];usage.update(opts[phases[i]][:-1]);changed |= phases[i]!=old
            if not changed:break
        candidate=score(usage)
        if candidate<best_score:best=phases;best_score=candidate
        if best_score[1]<=free_slots:
            return best,dict(method='deterministic_multistart',preferred_phase_index=preferred,
                final_score=list(best_score),iterations=iteration+1)
    initial=best
    import numpy as np
    from scipy.optimize import Bounds,LinearConstraint,milp
    from scipy.sparse import coo_array
    forced=set();phases=list(initial);pending=[]
    for i,opts in enumerate(options):
        distinct={}
        for phase,triples in enumerate(opts):
            if triples is not None:distinct.setdefault(frozenset(triples[:-1]),phase)
        pending.append((i,[(p,t) for t,p in distinct.items()]))
    # Choices containing a strict superset of another choice can never reduce
    # palette demand. Propagate forced words and collapse equivalent choices.
    while True:
        changed=False;remaining=[]
        for i,opts in pending:
            distinct={}
            for phase,triples in opts:distinct.setdefault(triples-forced,(phase,triples))
            keep=[v for t,v in distinct.items() if not any(u<t for u in distinct)]
            if len(keep)==1:
                phase,triples=keep[0];phases[i]=phase
                added=triples-forced;forced.update(triples);changed |= bool(added)
            else:remaining.append((i,keep))
        pending=remaining
        if not changed:break
    choices=[];group_members={};groups={}
    for i,opts in pending:
        key=tuple(sorted(tuple(sorted(t-forced)) for p,t in opts))
        if key not in groups:
            groups[key]=i;choices.append((i,opts));group_members[i]=[]
        group_members[groups[key]].append((i,{t-forced:p for p,t in opts}))
    words=sorted(set().union(*(t for i,opts in choices for p,t in opts))-forced)
    variables=[];by_row={}
    for i,opts in choices:
        by_row[i]=[]
        for phase,triples in opts:
            by_row[i].append(len(variables));variables.append((i,phase,triples))
    word_id={t:len(variables)+i for i,t in enumerate(words)}
    colors=sorted({t[0] for t in forced}|{t[0] for t in words})
    color_id={c:len(variables)+len(words)+i for i,c in enumerate(colors)}
    joint=joint_palette and mutable_colors is not None and tuple(mutable_counts)==(6,)*6
    fixed=dict(capacity)
    if joint:
        for color in mutable_colors:fixed[color]=fixed.get(color,0)-6
    allocation_id={c:len(variables)+len(words)+len(colors)+i for i,c in enumerate(colors)} if joint else {}
    n=len(variables)+len(words)+len(colors)+len(allocation_id);cost=np.zeros(n);integer=np.zeros(n,dtype=np.uint8)
    integer[:len(variables)]=1;cost[len(variables):len(variables)+len(words)]=1
    cost[len(variables)+len(words):len(variables)+len(words)+len(colors)]=10000
    for v in allocation_id.values():integer[v]=1
    upper=np.ones(n);upper[len(variables)+len(words):]=np.inf
    for v in allocation_id.values():upper[v]=6
    rr=[];cc=[];vv=[];lo=[];hi=[]
    def constraint(coeff,lower,upper):
        row=len(lo)
        for col,value in coeff:rr.append(row);cc.append(col);vv.append(value)
        lo.append(lower);hi.append(upper)
    for i,indices in by_row.items():constraint([(v,1) for v in indices],1,1)
    for v,(i,p,triples) in enumerate(variables):
        for triple in triples-forced:constraint([(v,1),(word_id[triple],-1)],-np.inf,0)
    if joint:constraint([(v,1) for v in allocation_id.values()],6,6)
    existing=Counter(t[0] for t in forced)
    for color in colors:
        coeff=[(word_id[t],1) for t in words if t[0]==color]+[(color_id[color],-1)]
        if joint:coeff.append((allocation_id[color],-6))
        constraint(coeff,-np.inf,fixed.get(color,0)-existing[color])
    if joint:constraint([(v,1) for v in color_id.values()],-np.inf,free_slots)
    matrix=coo_array((vv,(np.array(rr,dtype=np.int32),np.array(cc,dtype=np.int32))),shape=(len(lo),n)).tocsc()
    result=milp(cost,integrality=integer,bounds=Bounds(np.zeros(n),upper),
        constraints=LinearConstraint(matrix,lo,hi),options=dict(time_limit=time_limit,mip_rel_gap=0))
    if result.x is not None:
        for i,indices in by_row.items():
            selected=max(indices,key=lambda v:result.x[v]);assert result.x[selected]>.99
            selected_words=variables[selected][2]-forced
            for member,by_words in group_members[i]:phases[member]=by_words[selected_words]
    if result.x is None or (not joint and score(Counter(t for opts,p in zip(options,phases) for t in opts[p][:-1]))>best_score):phases=list(initial)
    allocated=[c for c,v in allocation_id.items() for _ in range(round(result.x[v]))] if joint and result.x is not None else None
    return phases,dict(mutable_colors=allocated,joint_palette_assignment=joint,status=int(result.status),message=result.message,
        flexible_rows=len(pending),distinct_row_choices=len(choices),variables=n,constraints=len(lo),
        objective=float(result.fun) if result.fun is not None else None,
        dual_bound=float(result.mip_dual_bound) if getattr(result,'mip_dual_bound',None) is not None else None)
