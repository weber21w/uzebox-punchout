"""Factor short-call Mac store pairs, then prove every original 77-clock row."""
import re
from mac_row_compiler import factor_rows,compact_layout,trim_delay_ladders,verify_rows


def compact(code,steps=600,fix_victory=False):
    blocks={};name=None
    for line in code[code.index('.section .text')+1:]:
        if line.startswith('.') or not line.strip():continue
        if line.endswith(':'):name=line[:-1];blocks[name]=[]
        else:blocks[name].append(line)
    rows=[name for name in blocks if name.startswith('po_mac_row_')];functions=[]
    for row in rows:
        todo=[row];stores=[]
        while todo:
            name=todo.pop()
            if name.startswith('po_local_'):continue
            for line in blocks[name]:
                if line.startswith(' std '):stores.append(line)
                if re.match(r'\s*r?(?:call|jmp) ',line):todo.append(line.split()[1])
        assert len({op.split(',')[0] for op in stores})==len(stores)
        functions.append(stores)
    original=verify_rows(code,functions)
    overrides={};aliases=[]
    if fix_victory:
        from repair_campaign_assets import victory_stores
        overrides=victory_stores();aliases=[967,968,969]
        for name,stores in overrides.items():functions[int(name.rsplit('_',1)[1])]=stores
        for row in aliases:functions[row]=[]
    raw=code[:code.index('.section .text')]+['.section .text']
    for name,lines in blocks.items():
        if name.startswith('po_local_'):continue
        if name in {f'po_mac_row_{r}' for r in aliases}:continue
        if name in overrides:lines=[*overrides[name],f' jmp po_mac_delay_{70-2*len(overrides[name])}']
        raw += [name+':']+[re.sub(r'po_local_\d+_(\d+)',r'po_mac_delay_\1',v) for v in lines]
    for delay in range(80,-1,-1):raw += ['po_mac_delay_'+str(delay)+':',' nop' if delay else ' ret']
    factored=factor_rows(raw,min_stores=3,max_steps=400,helper_prefix='po_mac_rechunk_')
    factored=factor_rows(factored,min_stores=2,max_steps=steps,helper_prefix='po_mac_pair_',call_bytes=2,call_cycles=8)
    # A final drawing call can return directly to its caller. Layout adds
    # the recovered clocks to that row's calibrated delay.
    tail_calls=0;at=0;folded=[]
    while at<len(factored):
        line=factored[at]
        if re.match(r'\s*r?call ',line) and at+1<len(factored) and factored[at+1].strip()=='ret':
            folded.append(re.sub(r'\b(rcall|call)\b',lambda m:'rjmp' if m[0]=='rcall' else 'jmp',line))
            at+=2;tail_calls+=1
        else:folded.append(line);at+=1
    factored=folded
    choices=[finish(factored,functions,n,aliases) for n in (6000,6800,7200,7600,7900)]
    output,report=min(choices,key=lambda item:item[1]['drawing_bytes'])
    return output,dict(rows=len(rows),row_cycles=77,original_bytes=original,
        original_bytes_saved=original-report['drawing_bytes'],pixels_exact=True,write_guards_verified=True,
        tail_calls_folded=tail_calls,victory_fixed=fix_victory,**report)


def finish(factored,functions,group_bytes,aliases=()):
    output=compact_layout(factored,group_bytes=group_bytes,center_ladders=True)
    output,trim=trim_delay_ladders(output)
    targets={v.split()[1] for v in output if re.match(r'\s*r?(?:call|jmp) ',v)}
    ladders={}
    for line in output:
        match=re.fullmatch(r'po_local_(\d+)_(\d+):',line)
        if match:ladders[int(match[1])]=max(ladders.get(int(match[1]),0),int(match[2]))
    replacements={};deleted=set()
    for group,top in ladders.items():
        n=top
        while n>=2:
            current=f'po_local_{group}_{n}';middle=f'po_local_{group}_{n-1}';target=f'po_local_{group}_{n-2}'
            if middle not in targets:
                replacements[current]=target;deleted.add(middle);targets.add(target);n-=2
            else:n-=1
    squeezed=[];at=0
    while at<len(output):
        line=output[at];name=line[:-1] if line.endswith(':') else ''
        if name in replacements:
            assert output[at+1].strip()=='nop';squeezed += [line,' rjmp '+replacements[name]];at+=2
        elif name in deleted:
            assert output[at+1].strip()=='nop';at+=2
        else:squeezed.append(line);at+=1
    output=squeezed
    if aliases:
        at=output.index('po_mac_row_0:')+1
        output[at:at]=[line for row in aliases for line in (f'.global po_mac_row_{row}',f'po_mac_row_{row}:')]
    size=verify_rows(output,functions)
    return output,dict(drawing_bytes=size,nop_pair_bytes_saved=len(deleted)*2,**trim)


if __name__=='__main__':
    import argparse,hashlib,json
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=root/'build/triplet-mac-pairs')
    parser.add_argument('--fix-victory',action='store_true')
    args=parser.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    source=root/'default/training-runtime/PlayableMode/mac_rows.inc'
    code,report=compact(source.read_text().splitlines(),fix_victory=args.fix_victory);data=('\n'.join(code)+'\n').encode()
    report['source_sha256']={str(v.relative_to(root)):hashlib.sha256(v.read_bytes()).hexdigest() for v in
        (source,Path(__file__),root/'tools/mac_row_compiler.py')}
    report['assembly_sha256']=hashlib.sha256(data).hexdigest()
    (out/'mac_rows.inc').write_bytes(data)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
