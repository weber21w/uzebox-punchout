"""Experimental Mac tail sharing with translated Y offsets.

Private row entries take 75 clocks and may move Y. A one-clock MOVW on
each side of the existing three-clock ICALL restores Y and preserves the
original 80-clock drawing slot. R22:R23 hold Y across the row call.
"""
from collections import Counter
import re


def parse(op):
    m=re.fullmatch(r'\s*std Y\+(\d+),r(\d+)',op)
    assert m,op
    return int(m[1]),int(m[2])


def normalize(sequence):
    anchor=min((x for x,c in sequence),default=0)
    return tuple((x-anchor,c) for x,c in sequence),anchor


def compile_rows(functions):
    functions=[tuple(map(parse,f)) for f in functions]
    counts=Counter(normalize(f[k:])[0] for f in functions for k in range(len(f)))
    chosen={t for t,n in counts.items() if n>1 and len(t)>=4}
    def parent(f,strict=False):
        for k in range(int(strict),len(f)):
            t,shift=normalize(f[k:])
            if t in chosen:return t,k,shift
        return (),len(f),0
    def path_cost(t):
        if not t:return 0
        p,k,shift=parent(t,True)
        return k*2+(2 if shift else 0)+(3+path_cost(p) if p else 4)
    while True:
        uses=Counter();adjusts=Counter()
        for f in functions:
            t,k,shift=parent(f)
            if t:uses[t]+=1;adjusts[t]+=bool(shift)
        for t in chosen:
            p,k,shift=parent(t,True)
            if p:uses[p]+=1;adjusts[p]+=bool(shift)
        bad=[]
        for t in chosen:
            p,k,shift=parent(t,True);n=uses[t]
            saving=(n-1)*(2*k+(4 if p else 2))-4*n-2*adjusts[t]
            if saving<=0:bad.append((saving,len(t),t))
        if bad:chosen.remove(min(bad)[2]);continue
        invalid=[]
        for f in functions:
            t,k,shift=parent(f)
            if t and 2*k+(2 if shift else 0)+4+4+3+path_cost(t)>75:
                while t:
                    invalid.append(t);t=parent(t,True)[0]
        if invalid:
            chosen.remove(min(set(invalid),key=lambda t:(uses[t],len(t),t)));continue
        break
    tails=sorted(chosen,key=lambda t:(-len(t),t))
    names={t:'po_shift_tail_'+str(i) for i,t in enumerate(tails)}
    def stores(f):return [f' std Y+{x},r{c}' for x,c in f]
    blocks=[];entries=[];tail_bodies={}
    for i,f in enumerate(functions):
        t,k,shift=parent(f);body=stores(f[:k])
        if shift:body.append(f' adiw r28,{shift}')
        if t:body.extend([['call','po_shift_delay_0'],['jmp',names[t]]])
        else:body.append(['jmp','po_shift_delay_0'])
        blocks.append(('po_mac_row_'+str(i),body));entries.append((body,t))
    for t in tails:
        p,k,shift=parent(t,True);body=stores(t[:k])
        if shift:body.append(f' adiw r28,{shift}')
        body.append(['jmp',names[p]] if p else ' ret')
        blocks.append((names[t],body));tail_bodies[t]=body
    for n in range(72,-1,-1):blocks.append(('po_shift_delay_'+str(n),[' nop' if n else ' ret']))
    width=lambda op:4 if isinstance(op,list) and op[0] in ('jmp','call') else 2
    def cost(op):
        if isinstance(op,list):return dict(call=4,rcall=3,jmp=3,rjmp=2)[op[0]]
        return dict(std=2,adiw=2,ret=4,nop=1)[op.split()[0]]
    def tail_cost(t):
        body=tail_bodies[t];p=parent(t,True)[0]
        return sum(map(cost,body))+(tail_cost(p) if p else 0)
    def delays():
        for body,t in entries:
            prefix=sum(map(cost,body[:-2] if t else body[:-1]))
            call=body[-2] if t else body[-1]
            remaining=75-prefix-cost(call)-4-(cost(body[-1])+tail_cost(t) if t else 0)
            assert 0<=remaining<=72,remaining
            call[1]='po_shift_delay_'+str(remaining)
    while True:
        delays();labels={};pc=0
        for name,body in blocks:labels[name]=pc;pc+=sum(map(width,body))
        changed=False;at=0
        for name,body in blocks:
            for op in body:
                old=width(op)
                if isinstance(op,list) and op[0] in ('jmp','call') and -2048<=(labels[op[1]]-at-2)//2<=2047:
                    op[0]='r'+op[0];changed=True
                at+=old
        if not changed:break
    delays()
    code=['.section .text']
    for name,body in blocks:
        code.extend(['.global '+name,name+':'])
        code.extend(' '+' '.join(op) if isinstance(op,list) else op for op in body)
    return code,dict(drawing_bytes=pc,shared_tails=len(tails),row_cycles=75,caller_slot_cycles=80)
