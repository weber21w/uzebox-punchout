"""Share Mac pixel-store suffixes without changing the 77-cycle drawing slot.

Stores touch distinct offsets, so they may be reordered before suffix sharing.
Every generated entry is simulated below: pixel writes and cycles must match.
"""
from collections import Counter

def rebalance_linker_relaxation(code,row_cycles=77):
    """Balance actual post-trim branch widths before the linker relaxes them.

    Trimming a delay ladder can bring a formerly far CALL within RCALL range.
    Account for that clock and extend only the required ladder, rather than
    relying on the pre-trim distance. Used by the native diagnostic compiler.
    """
    import re
    changed_branches=extended=protected=protected_returns=0
    for iteration in range(1000):
        begin=code.index('.section .text')+1;labels={};indices={};ops=[];addresses=[];at=0
        for index,line in enumerate(code[begin:],begin):
            if not line.strip() or line.startswith('.'):continue
            if line.endswith(':'):labels[line[:-1]]=len(ops)
            else:
                ops.append(line.strip());indices[len(ops)-1]=index;addresses.append(at)
                at+=4 if line.strip().startswith(('call ','jmp ','lds ')) else 2
        edits={};fallthrough=None
        for ip,op in enumerate(ops):
            if not op.startswith(('call ','rcall ','jmp ','rjmp ')):continue
            inst,target=op.split();distance=(addresses[labels[target]]-addresses[ip]-2)//2
            size=4 if inst in ('call','jmp') else 2
            if inst in ('call','rcall') and ip+1<len(ops) and ops[ip+1]=='ret':
                # AVR ld also turns CALL; RET into JMP and deletes the RET.
                # A barrier keeps that timing-sensitive call intact.
                code.insert(indices[ip]+1,' nop');protected_returns+=1
                fallthrough='call_return';break
            if size==4 and addresses[labels[target]]>addresses[ip]:
                # Shrinking this forward branch moves its target back one
                # word; the linker can relax the 2048-word boundary too.
                distance-=1
            if inst in ('jmp','rjmp') and addresses[labels[target]]==addresses[ip]+size:
                # ld --relax deletes jumps to the following instruction. Their
                # clocks are intentional here; a zero Y adjustment retains them in one word.
                fallthrough=(indices[ip],3 if inst=='jmp' else 2);break
            new=('r' if -2048<=distance<=2047 else '')+inst.lstrip('r')+' '+target
            if new!=op:edits[indices[ip]]=' '+new
        if fallthrough=='call_return':continue
        if fallthrough:
            index,count=fallthrough;code[index:index+1]=[' adiw r28,0']+[' nop']*(count-2);changed_branches+=1;protected+=1
            continue
        if edits:
            changed_branches+=len(edits)
            code=[edits.get(i,line) for i,line in enumerate(code)]
            continue
        def elapsed(name):
            ip=labels[name];stack=[];total=0
            for _ in range(2000):
                op=ops[ip];inst=op.split()[0]
                total+=dict(std=2,adiw=2,sbiw=2,lds=2,movw=1,nop=1,ret=4,call=4,rcall=3,jmp=3,rjmp=2)[inst]
                if inst=='ret':
                    if not stack:return total
                    ip=stack.pop();continue
                if inst in ('call','rcall','jmp','rjmp'):
                    if inst in ('call','rcall'):stack.append(ip+1)
                    ip=labels[op.split()[1]];continue
                ip+=1
            raise AssertionError(('Row did not return',name))
        additions={}
        for name in labels:
            if not name.startswith('po_mac_row_'):continue
            delta=row_cycles-elapsed(name)
            if not delta:continue
            start=labels[name];end=min((v for v in labels.values() if v>start),default=len(ops))
            for ip in range(start,end):
                match=re.search(r'po_local_(\d+)_(\d+)',ops[ip])
                if not match:continue
                group,n=map(int,match.groups());wanted=n+delta
                assert wanted>=0,(name,'No remaining delay',wanted)
                target=f'po_local_{group}_{wanted}'
                edits[indices[ip]]=' '+ops[ip][:match.start()]+target
                top=max(int(m[1]) for label in labels if (m:=re.fullmatch(rf'po_local_{group}_(\d+)',label)))
                if wanted>top:additions[group]=max(wanted,additions.get(group,top))
                break
            else:raise AssertionError((name,'No adjustable delay',delta))
        if not edits:return code,dict(branches_rebalanced=changed_branches,ladder_nops_added=extended,fallthrough_jumps_protected=protected,call_returns_protected=protected_returns,iterations=iteration+1)
        code=[edits.get(i,line) for i,line in enumerate(code)]
        for group,wanted in additions.items():
            existing=[int(m[1]) for line in code if (m:=re.fullmatch(rf'po_local_{group}_(\d+):',line))]
            top=max(existing);where=code.index(f'po_local_{group}_{top}:');extra=[]
            for n in range(wanted,top,-1):extra += [f'po_local_{group}_{n}:',' nop'];extended+=1
            code[where:where]=extra
    raise AssertionError(('Post-trim branch balancing did not converge',changed_branches,extended,protected,protected_returns))


def trim_delay_ladders(code):
    """Drop only unreachable leading NOPs, retaining every referenced delay.

    Drawing blocks end in a jump or return; delay ladders fall through from
    their highest referenced label down to their RET. No instruction on a
    drawing path is changed or relaxed.
    """
    import re
    references={}
    for line in code:
        m=re.fullmatch(r'\s*(?:r?call|r?jmp) po_local_(\d+)_(\d+)\s*',line)
        if m:references[m[1]]=max(references.get(m[1],-1),int(m[2]))
    output=[];removed=0;i=0
    while i<len(code):
        m=re.fullmatch(r'po_local_(\d+)_(\d+):',code[i])
        if m and int(m[2])>references.get(m[1],-1):
            assert i+1<len(code) and code[i+1].strip()=='nop'
            # The first removed label follows a terminal transfer; later
            # removed labels follow the NOP just removed from this prefix.
            if not removed or not re.fullmatch(r'po_local_\d+_\d+:',code[i-2] if i>=2 else ''):
                previous=next((line.strip() for line in reversed(output) if line.strip() and not line.startswith('.')), '')
                assert previous=='ret' or re.fullmatch(r'r?jmp \S+',previous),previous
            removed+=1;i+=2;continue
        output.append(code[i]);i+=1
    return output,dict(removed_nops=removed,flash_bytes_saved=removed*2,
                       highest_referenced_delays={int(k):v for k,v in references.items()})


def _plan(functions, row_cycles=77):
    counts = Counter(f[k:] for f in functions for k in range(len(f)))
    chosen = {s for s, n in counts.items() if n > 1 and len(s) >= 3}

    def parent(f, strict=False):
        return next((f[k:] for k in range(int(strict), len(f)) if f[k:] in chosen), ())

    while True:
        users = Counter(parent(f) for f in functions)
        users.update(parent(t, True) for t in chosen)
        bad = []
        for t in chosen:
            p = parent(t, True)
            n = users[t]
            # Estimate sharing benefit; final candidates are compared by emitted size.
            saving = (n - 1) * (2 * (len(t) - len(p)) + (4 if p else 2)) - 4 * n
            if saving <= 0:
                bad.append((saving, len(t), t))
        if bad:
            chosen.remove(min(bad)[2])
            continue
        # Every nested far jump costs three cycles. Keep the worst-case path
        # within budget before relaxing any branches to their short forms.
        invalid = []
        for f in functions:
            t = parent(f)
            chain = []
            while t:
                chain.append(t)
                t = parent(t, True)
            if chain and row_cycles - 15 - 2 * len(f) - 3 * (len(chain) - 1) < 0:
                invalid.extend(chain)
        if not invalid:
            break
        chosen.remove(min(set(invalid), key=lambda t: (users[t], len(t), t)))
    return chosen, parent


def _emit(functions, rows, row_cycles=77, extended=False):
    chosen, parent = _plan(functions, row_cycles)
    tails = sorted(chosen, key=lambda t: (-len(t), t))
    names = {t: 'po_mac_tail_' + str(i) for i, t in enumerate(tails)}
    # Mutable instructions allow branch relaxation after exact layout is known.
    blocks = []
    entries = []
    for i, f in enumerate(functions):
        t = parent(f)
        body = list(f[:len(f) - len(t)])
        if t:
            body += [['call', 'po_mac_delay_0'], ['jmp', names[t]]]
        else:
            body += [['jmp', 'po_mac_delay_0']]
        entries.append((f, t, body))
        blocks.append(('po_mac_row_' + str(i), body))
    tail_bodies = {}
    for t in tails:
        p = parent(t, True)
        body = list(t[:len(t) - len(p)])
        body += [['jmp', names[p]]] if p else [' ret']
        tail_bodies[t] = body
        blocks.append((names[t], body))
    for n in range(71, -1, -1):
        blocks.append(('po_mac_delay_' + str(n), [' nop' if n else ' ret']))

    def width(ins):
        return 4 if (isinstance(ins, list) and ins[0] in ('jmp', 'call')) or (extended and isinstance(ins,str) and ins.strip().startswith('lds ')) else 2

    def cycles(ins):
        return {'jmp': 3, 'rjmp': 2, 'call': 4, 'rcall': 3}[ins[0]]

    def tail_cycles(t):
        if not t:
            return 0
        p = parent(t, True)
        return 2 * (len(t) - len(p)) + (cycles(tail_bodies[t][-1]) + tail_cycles(p) if p else 4)

    def delays():
        for f, t, body in entries:
            prefix = 2 * (len(f) - len(t))
            if t:
                # delay call returns, then tail jump ultimately returns to scanout.
                delay = row_cycles - prefix - cycles(body[-2]) - 4 - cycles(body[-1]) - tail_cycles(t)
                body[-2][1] = 'po_mac_delay_' + str(delay)
            else:
                delay = row_cycles - prefix - cycles(body[-1]) - 4
                body[-1][1] = 'po_mac_delay_' + str(delay)
            assert 0 <= delay <= 71

    # Delay routines follow all drawing entries. Shortening a forward branch
    # and increasing its compensating delay can only bring that target closer.
    # Recompute both layout and delay targets to a fixed point; verify all
    # resulting displacements and 77-cycle paths before emitting assembly.
    while True:
        delays()
        labels = {}
        pc = 0
        for name, body in blocks:
            labels[name] = pc
            pc += sum(width(ins) for ins in body)
        changed = False
        at = 0
        for name, body in blocks:
            for ins in body:
                old_width = width(ins)
                if isinstance(ins, list) and ins[0] in ('jmp','call') and ins[1].startswith(('po_mac_tail_','po_mac_delay_')):
                    offset = (labels[ins[1]] - (at + 2)) // 2
                    if -2048 <= offset <= 2047:
                        ins[0] = 'r'+ins[0]
                        changed = True
                at += old_width
        if not changed:
            break
    delays()
    code = ['.section .progmem.data', '.global po_mac_rows', 'po_mac_rows:']
    code += [f' .word pm(po_mac_row_{i})' for i in rows]
    code.append('.section .text')
    for name, body in blocks:
        code.append(name + ':')
        code += [(' ' + ' '.join(ins)) if isinstance(ins, list) else ins for ins in body]
    return code, dict(drawing_bytes=pc, shared_tails=len(tails))


def verify_rows(code, functions, row_cycles=77):
    """Execute the generated instruction subset for every unique row."""
    labels = {}
    program = []
    addresses = []
    pc = 0
    for line in code[code.index('.section .text') + 1:]:
        if line.startswith('.global'):continue
        if line.endswith(':'):
            labels[line[:-1]] = len(program)
        else:
            op, *arg = line.strip().split()
            program.append((op, arg[0] if arg else ''))
            addresses.append(pc)
            pc += 4 if op in ('call', 'jmp') else 2
    for i, expected in enumerate(functions):
        ip = labels['po_mac_row_' + str(i)]
        stack = []
        writes = []
        elapsed = 0
        for _ in range(200):
            op, arg = program[ip]
            if op == 'std':
                writes.append(' std ' + arg)
                elapsed += 2
            elif op == 'nop':
                elapsed += 1
            elif op == 'ret':
                elapsed += 4
                if not stack:
                    break
                ip = stack.pop()
                continue
            elif op in ('call', 'jmp', 'rcall', 'rjmp'):
                elapsed += {'call': 4, 'jmp': 3, 'rcall': 3, 'rjmp': 2}[op]
                if op.startswith('r'):
                    offset = (addresses[labels[arg]] - addresses[ip] - 2) // 2
                    assert -2048 <= offset <= 2047, (i, op, offset)
                if op in ('call', 'rcall'):
                    stack.append(ip + 1)
                ip = labels[arg]
                continue
            else:
                raise AssertionError(op)
            ip += 1
        else:
            raise AssertionError(('unterminated row', i))
        assert elapsed == row_cycles, (i, elapsed, row_cycles)
        assert sorted(writes) == sorted(expected), (i, writes, expected)
    return pc


def compile_rows(functions, rows, row_cycles=77):
    # Reordering is valid only because every store writes a different pixel.
    for f in functions:
        offsets = [op.split(',')[0] for op in f]
        assert len(set(offsets)) == len(offsets)
    assert all(0 <= i < len(functions) for i in rows)
    frequencies = Counter(op for f in functions for op in f)
    # Group rows by shared suffix stores, selecting the most common remaining
    # store within each group. Stores affect distinct pixels, so this preserves
    # the image while exposing sharing missed by one global frequency order.
    def grouped(indices, remaining, result, suffix=()):
        if not indices:return
        counts=Counter(op for i in indices for op in remaining[i])
        if not counts:
            for i in indices:result[i]=suffix
            return
        op=max(counts,key=lambda op:(counts[op],op))
        yes=[i for i in indices if op in remaining[i]]
        no=[i for i in indices if op not in remaining[i]]
        for i in yes:remaining[i].remove(op)
        grouped(yes,remaining,result,(op,)+suffix)
        grouped(no,remaining,result,suffix)
    clustered=[None]*len(functions)
    grouped(list(range(len(functions))),[set(f) for f in functions],clustered)
    candidates = []
    orders=(('raster',functions),
            ('frequency',[tuple(sorted(f,key=lambda op:(frequencies[op],op))) for f in functions]),
            ('grouped',clustered))
    measurements={}
    for name,ordered in orders:
        code, stats = _emit(ordered, rows, row_cycles)
        assert verify_rows(code, functions, row_cycles) == stats['drawing_bytes']
        measurements[name]=stats['drawing_bytes']
        candidates.append((code,dict(stats,store_order=name)))
    code,stats=min(candidates,key=lambda candidate:candidate[1]['drawing_bytes'])
    stats['candidate_bytes']=measurements
    factored=factor_rows(code)
    size=verify_rows(factored,functions,row_cycles)
    if size<stats['drawing_bytes']:
        stats['subset_savings']=stats['drawing_bytes']-size
        stats['drawing_bytes']=size;code=factored
    compact=compact_layout(code,row_cycles)
    size=verify_rows(compact,functions,row_cycles)
    if size<stats['drawing_bytes']:
        stats['layout_savings']=stats['drawing_bytes']-size
        stats['drawing_bytes']=size;code=compact
    return code,stats


def factor_rows(code, min_stores=4, max_steps=100, helper_prefix='po_mac_chunk_',call_bytes=4,call_cycles=8,protect_register_state=False):
    from collections import defaultdict
    import re
    blocks={};head=[];name=None
    for line in code:
        if line.startswith('.global'):continue
        if line.endswith(':'):name=line[:-1];blocks[name]=[]
        elif name:blocks[name].append(line)
        else:head.append(line)
    rows=[k for k in blocks if k.startswith('po_mac_row_')];budget={};owners=defaultdict(set)
    for r in rows:
     todo=[r];seen=set()
     while todo:
      b=todo.pop()
      if b in seen:continue
      seen.add(b);owners[b].add(r)
      for line in blocks[b]:
       if not re.match(r' (?:r?jmp|r?call) ',line):continue
       target=line.split()[1]
       if target.startswith('po_mac_delay_'):budget[r]=int(target.rsplit('_',1)[1])
       else:todo.append(target)
    helpers=[];saved=0
    for step in range(max_steps):
     occ=defaultdict(list);runs=[]
     for b,lines in blocks.items():
      if b.startswith('po_mac_delay_') or not owners[b]:continue
      # Native rows can move Y or load a different r21 color between stores.
      # Hoisting stores out of those blocks would change their meaning.
      if protect_register_state and any(line.strip().startswith(('adiw ','sbiw ','lds ')) for line in lines):continue
      if min(budget[r] for r in owners[b])<call_cycles:continue
      ops=frozenset(x for x in lines if x.startswith(' std '))
      if len(ops)>=min_stores:runs.append((b,ops))
     # Stores within a block are independent; expose common sets, not just substrings.
     candidates=set()
     for j,(b,ops) in enumerate(runs):
      for _,other in runs[:j]:
       common=ops&other
       if len(common)>=min_stores:candidates.add(common)
     for seq in sorted(candidates,key=lambda v:tuple(sorted(v))):
      uses=[(b,0) for b,ops in runs if seq<=ops]
      if len(uses)>1:occ[tuple(sorted(seq))]=uses
     best=None
     for seq,uses in occ.items():
      if len(uses)<2:continue
      charges=defaultdict(int)
      for b,i in uses:
       for r in owners[b]:charges[r]+=call_cycles
      if any(budget[r]<n for r,n in charges.items()):continue
      gain=(2*len(seq)-call_bytes)*len(uses)-(2*len(seq)+2)
      if gain>0 and (best is None or gain>best[0]):best=(gain,seq,uses,charges)
     if best is None:break
     gain,seq,uses,charges=best;helper=helper_prefix+str(step);helpers.append((helper,list(seq)+[' ret']))
     for b,i in uses:blocks[b]=[' call '+helper]+[line for line in blocks[b] if line not in seq]
     for r,n in charges.items():budget[r]-=n
     saved+=gain
    for r in rows:
     blocks[r]=[re.sub(r'po_mac_delay_\d+',f'po_mac_delay_{budget[r]}',line) if 'po_mac_delay_' in line else line for line in blocks[r]]
    out=[]
    for b,lines in blocks.items():
     if b=='po_mac_rows':out+=['.section .progmem.data','.global po_mac_rows',b+':',*lines];continue
     if b==rows[0]:out+=['.section .text']
     if b in rows:out+=['.global '+b]
     out +=[b+':',*lines]
    for b,lines in helpers:out +=[b+':',*lines]
    return out


def compact_layout(code, row_cycles=77, group_bytes=2800, center_ladders=False):
    """Cluster shared tails and use local delay ladders; preserve every row cycle."""
    import re, collections
    blocks={};name=None
    for line in code[code.index('.section .text')+1:]:
     if not line.strip() or line.startswith('.'):continue
     if line.endswith(':'):name=line[:-1];blocks[name]=[]
     else:blocks[name].append(line.strip())
    rows=[b for b in blocks if b.startswith('po_mac_row_')]
    for name in list(blocks):
     if name.startswith('po_mac_delay_'):del blocks[name]
    def width(op):return 4 if op.startswith(('call ','jmp ','lds ')) else 2
    def layout(order):
     labels={};pc=0
     for b in order:
      labels[b]=pc;pc+=sum(map(width,blocks[b]))
     return labels,pc
    # Place shared drawing blocks near the median of the rows which use them.
    owners=collections.defaultdict(list)
    for i,r in enumerate(rows):
     todo=[r];seen=set()
     while todo:
      b=todo.pop()
      if b in seen:continue
      seen.add(b);owners[b].append(i)
      for op in blocks[b]:
       if op.startswith(('call ','rcall ','jmp ','rjmp ')):
        dest=op.split()[1]
        if dest in blocks:todo.append(dest)
    order=sorted(blocks,key=lambda b:(sorted(owners[b])[len(owners[b])//2] if owners[b] else 0,b not in rows,b))
    # Each row receives a nearby delay ladder; jump over ladders only through
    # existing returns/tail jumps, so no drawing path can fall through into one.
    groups=[];group=[];size=0
    for b in order:
     group.append(b);size+=sum(map(width,blocks[b]))
     if size>=group_bytes:groups.append(group);group=[];size=0
    if group:groups.append(group)
    order=[]
    for g,group in enumerate(groups):
     split=len(group)
     if center_ladders:
      half=sum(sum(map(width,blocks[b])) for b in group)//2;used=0
      for split,b in enumerate(group,1):
       used+=sum(map(width,blocks[b]))
       if used>=half:break
     order+=group[:split]
     for b in group:
      blocks[b]=[re.sub(r'po_mac_delay_(\d+)',rf'po_local_{g}_\1',op) for op in blocks[b]]
     for n in range(80,-1,-1):
      b=f'po_local_{g}_{n}';blocks[b]=['nop' if n else 'ret'];order.append(b)
     order+=group[split:]
    def row_time(r):
     todo=[r];total=0
     while todo:
      b=todo.pop()
      if b.startswith('po_local_'):total+=int(b.rsplit('_',1)[1])+4;continue
      for op in blocks[b]:
       inst=op.split()[0];total+={'std':2,'adiw':2,'sbiw':2,'lds':2,'ret':4,'nop':1,'call':4,'rcall':3,'jmp':3,'rjmp':2}[inst]
       if inst in ('call','rcall','jmp','rjmp'):todo.append(op.split()[1])
     return total
    for iteration in range(30):
     labels,size=layout(order);changed=False
     for b in order:
      at=labels[b]
      for i,op in enumerate(blocks[b]):
       before=width(op)
       if op.startswith(('call ','rcall ','jmp ','rjmp ')):
        inst,dest=op.split();short=-2048<=(labels[dest]-at-2)//2<=2047
        new=('r' if short else '')+inst.lstrip('r')+' '+dest
        if new!=op:blocks[b][i]=new;changed=True
       at+=before
     for r in rows:
      difference=row_cycles-row_time(r)
      if difference:
       for i,op in enumerate(blocks[r]):
        match=re.search(r'po_local_(\d+)_(\d+)',op)
        if match:
         delay=int(match[2])+difference
         if delay<0:
          # Clustering can move a shared chunk beyond RCALL/RJMP range.
          # A row with no delay left cannot absorb the extra clock. Keep
          # a nearby copy of one far target, then relax and rebalance again.
          def far_path(b,seen):
           if b in seen or b.startswith('po_local_'):return None
           for j,op in enumerate(blocks[b]):
            if not op.startswith(('call ','jmp ','rcall ','rjmp ')):continue
            inst,target=op.split();edge=(b,j,inst,target)
            if inst in ('call','jmp'):return [edge]
            nested=far_path(target,seen|{b})
            if nested:return [edge]+nested
           return None
          path=far_path(r,set());assert path,(r,delay)
          child=None
          for depth,(parent,j,inst,target) in enumerate(reversed(path)):
           if child is None:
            clone=target+'_near_'+r+'_'+str(iteration)
            if target.startswith('po_local_'):blocks[clone]=['nop']*int(target.rsplit('_',1)[1])+['ret']
            else:blocks[clone]=blocks[target].copy()
            order.insert(order.index(r),clone);child=clone
           replacement='r'+inst.lstrip('r')+' '+child
           if parent==r:blocks[r][j]=replacement
           else:
            clone=parent+'_near_'+r+'_'+str(iteration)+'_'+str(depth)
            blocks[clone]=blocks[parent].copy();blocks[clone][j]=replacement
            order.insert(order.index(r),clone);child=clone
          changed=True;break
         assert delay<=80,(r,delay)
         blocks[r][i]=op[:match.start()]+f'po_local_{match[1]}_{delay}';changed=True;break
       else:raise AssertionError(r)
     if not changed:break
    assert not changed, 'Mac branch layout did not converge'
    out=code[:code.index('.section .text')]+['.section .text']
    for b in order:out += (['.global '+b] if b in rows else [])+[b+':']+[' '+op for op in blocks[b]]
    return out
