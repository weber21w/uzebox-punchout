#!/usr/bin/env python3
"""Compile and verify observed single/dual-actor 77-clock drawing recipes.

Single-actor entries use the existing fixed-clock compiler. Dual entries call
an unpadded A body, then tail-dispatch to a calibrated B entry. Raw bodies
restore Y from X; the wrapper saves X before drawing either actor. Addresses
of additional RGB colors are fixtures. This never builds a cartridge.
"""
import argparse,hashlib,json,re,subprocess,sys
from collections import Counter
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from compile_native_mac_rows import grouped_stores
from test_native_mac_composite_rows import program_for,REGS

ROOT=Path(__file__).resolve().parents[1]

def raw_plan(functions,fast,pairs):
    ids=sorted(fast);seq=[]
    for fid in ids:
        ops=[op for op in functions[fid]['ops'] if op.strip() not in ('nop','ret')]
        while ops and ops[-1].strip().startswith('sbiw '):ops.pop()
        seq.append(tuple(ops))
    ordered=grouped_stores(seq);by_id=dict(zip(ids,ordered))
    counts=Counter(f[k:] for f in ordered for k in range(len(f)))
    chosen={s for s,n in counts.items() if n>1 and len(s)>=3}
    def parent(f,strict=False):return next((f[k:] for k in range(int(strict),len(f)) if f[k:] in chosen),())
    while True:
        uses=Counter(parent(f) for f in ordered);uses.update(parent(t,True) for t in chosen)
        bad=[]
        for t in chosen:
            p=parent(t,True);n=uses[t]
            saving=(n-1)*(2*(len(t)-len(p))+(4 if p else 4))-4*n
            if saving<=0:bad.append((saving,len(t),t))
        if bad:chosen.remove(min(bad)[2]);continue
        def chain(f):
            result=[];t=parent(f)
            while t:result.append(t);t=parent(t,True)
            return result
        paths={fid:chain(f) for fid,f in by_id.items()}
        times={fid:5+2*len(f)+3*len(paths[fid]) for fid,f in by_id.items()}
        invalid=[]
        for i,j in pairs:
            if times[i]+times[j]>66:invalid.extend(paths[i]+paths[j])
        if not invalid:break
        chosen.remove(min(set(invalid),key=lambda t:(uses[t],len(t),t)))
    tails=sorted(chosen,key=lambda t:(-len(t),t));names={t:'native_raw_tail_'+str(i) for i,t in enumerate(tails)}
    blocks={}
    for fid,f in by_id.items():
        t=parent(f);prefix=f[:len(f)-len(t)] if t else f
        blocks['native_raw_'+str(fid)]=list(prefix)+([' jmp '+names[t]] if t else [' movw r28,r26',' ret'])
    for t in tails:
        p=parent(t,True);prefix=t[:len(t)-len(p)] if p else t
        blocks[names[t]]=list(prefix)+([' jmp '+names[p]] if p else [' movw r28,r26',' ret'])
    return blocks,dict(raw_bodies=len(ids),shared_tails=len(tails))

def width(op):return 4 if op.strip().startswith(('call ','jmp ','lds ')) else 2
def op_cost(op):return dict(std=2,adiw=2,sbiw=2,lds=2,movw=1,add=1,adc=1,ret=4,
    nop=1,call=4,rcall=3,jmp=3,rjmp=2,ijmp=2)[op.split()[0]]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--geometry',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--steps',type=int,default=300)
    p.add_argument('--max-dual-stores',type=int,default=1000)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    functions=json.loads((a.geometry/'functions.json').read_text());recipes=json.loads((a.geometry/'recipes.json').read_text())
    assert json.loads((a.geometry/'validation.json').read_text())['geometry_fits']
    original_functions=list(functions);function_lookup={tuple(f['ops']):i for i,f in enumerate(functions)};converted=0
    for r in recipes:
        if r['mode']!='dual' or sum(len(functions[fid]['points']) for fid,left in r['entries'])<=a.max_dual_stores:continue
        r['original_entries']=r['entries']
        points=sorted((x+left,color,flag) for fid,left in r['entries'] for x,color,flag in functions[fid]['points'])
        left,ops,clocks=program_for(points);key=tuple(ops)
        if key not in function_lookup:
            function_lookup[key]=len(functions)
            functions.append(dict(points=[[x-left,color,flag] for x,color,flag in points],
                ops=ops,minimum_clocks=clocks,legacy_row=None))
        fid=function_lookup[key];r['entries']=[(fid,left)];r['mode']='composite';converted+=1
        assert sorted((x+left,c,l) for x,c,l in functions[fid]['points'])==points
    (out/'functions.json').write_text(json.dumps(functions)+'\n')
    pairs=sorted({(r['entries'][0][0],r['entries'][1][0]) for r in recipes if r['mode']=='dual'})
    fast={fid for pair in pairs for fid in pair};singles={r['entries'][0][0] for r in recipes if r['mode']!='dual'}
    # The hidden pipeline and absent actors still require a real blank entry,
    # even if no observed visible recipe selected it after optimization.
    singles.add(next(i for i,f in enumerate(functions) if not f['points']))
    stock_ids=sorted(singles-fast);stock=out/'single-catalog';stock.mkdir(exist_ok=True)
    (stock/'functions.json').write_text(json.dumps([functions[i] for i in stock_ids])+'\n')
    subprocess.run([sys.executable,str(ROOT/'tools/compile_native_mac_rows.py'),'--catalog',str(stock),
        '--output',str(out/'single-rows'),'--steps',str(a.steps)],check=True,stdout=subprocess.DEVNULL)
    stock_code=(out/'single-rows/mac_rows.inc').read_text()
    stock_code=re.sub(r'native_mac_row_(\d+)',lambda m:'native_single_row_'+str(stock_ids[int(m[1])]),stock_code)
    stock_code=stock_code.replace('po_mac_','native_single_po_mac_').replace('po_local_','native_single_po_local_')
    (out/'single.inc').write_text(stock_code)
    blocks,stats=raw_plan(functions,fast,pairs);raw_order=list(blocks)
    a_ids=sorted({i for i,j in pairs});shared_singles=sorted(singles&fast)
    # Known raw timings follow the graph, independent of absolute placement.
    def time(name):
        total=0
        for op in blocks[name]:
            total+=op_cost(op)
            if op.strip().startswith(('jmp ','rjmp ')):total+=time(op.split()[1])
        return total
    labels={};a_headers={};single_headers={};b_headers={};pair_names={};prefix_size=(out/'single-rows/rows.bin').stat().st_size
    for iteration in range(40):
        at=prefix_size;layout_changed=False
        for name in raw_order:labels[name]=at;at+=sum(map(width,blocks[name]))
        for fid in a_ids:
            name='native_dual_a_'+str(fid);labels[name]=at
            blocks[name]=a_headers.get(name,[' movw r26,r28',' call native_raw_'+str(fid),' movw r28,r4',
                ' add r28,r23',' adc r29,r3',' movw r30,r24',' ijmp']).copy()
            at+=sum(map(width,blocks[name]))
        # Single fast entries are padded after their shared body time is known.
        for fid in shared_singles:
            name='native_single_row_'+str(fid);labels[name]=at
            body=single_headers.get(name,[' movw r26,r28',' call native_dual_delay_0',' jmp native_raw_'+str(fid)])
            blocks[name]=body;at+=sum(map(width,body))
        # Distinct required B times share an entry across all equivalent pairs.
        wanted={}
        for i,j in pairs:
            entry='native_dual_a_'+str(i);call_at=labels[entry]+2
            near=-2048<=(labels['native_raw_'+str(i)]-call_at-2)//2<=2047
            blocks[entry][1]=(' rcall ' if near else ' call ')+'native_raw_'+str(i)
            if blocks[entry]!=a_headers.get(entry):layout_changed=True
            a_headers[entry]=blocks[entry].copy()
            needed=77-(1+(3 if near else 4)+time('native_raw_'+str(i))+4+2)
            key=(j,needed);wanted.setdefault(key,'native_dual_b_'+str(len(wanted)));pair_names[(i,j)]=wanted[key]
        for (fid,needed),name in wanted.items():
            labels[name]=at
            body=b_headers.get(name,[' call native_dual_delay_0',' jmp native_raw_'+str(fid)])
            blocks[name]=body;at+=sum(map(width,body))
        for n in range(80,-1,-1):labels['native_dual_delay_'+str(n)]=at;at+=2
        changed=layout_changed
        for name in raw_order:
            here=labels[name]
            for index,op in enumerate(blocks[name]):
                if op.strip().startswith(('jmp ','rjmp ')):
                    target=op.split()[1];near=-2048<=(labels[target]-here-2)//2<=2047
                    new=(' rjmp ' if near else ' jmp ')+target
                    if new!=op:blocks[name][index]=new;changed=True
                here+=width(op)
        for fid in shared_singles:
            name='native_single_row_'+str(fid);raw='native_raw_'+str(fid);needed=76-time(raw)
            call_near=-2048<=(labels['native_dual_delay_0']-(labels[name]+2)-2)//2<=2047
            jump_near=-2048<=(labels[raw]-(labels[name]+(4 if call_near else 6))-2)//2<=2047
            delay=needed-(3 if call_near else 4)-4-(2 if jump_near else 3);assert delay>=0,(fid,delay)
            body=[' movw r26,r28',(' rcall ' if call_near else ' call ')+'native_dual_delay_'+str(delay),
                (' rjmp ' if jump_near else ' jmp ')+raw]
            if body!=single_headers.get(name):changed=True
            single_headers[name]=body;blocks[name]=body
        next_b={}
        for (fid,needed),name in wanted.items():
            raw='native_raw_'+str(fid);padding=needed-time(raw);assert padding>=0,(fid,padding)
            if padding<3:
                # Dense exceptions cannot pay even a tail jump. Keep their
                # short raw body inline and retain its exact final restore.
                def flatten(n):
                    result=[]
                    for op in blocks[n]:
                        if op.strip().startswith(('jmp ','rjmp ')):result.extend(flatten(op.split()[1]))
                        else:result.append(op)
                    return result
                flat=flatten(raw);inline_padding=needed-sum(map(op_cost,flat));assert inline_padding>=0
                body=[' nop']*inline_padding+flat
            elif padding<11:
                near=-2048<=(labels[raw]-(labels[name]+2*(padding-2))-2)//2<=2047
                cost=2 if near else 3;body=[' nop']*(padding-cost)+[(' rjmp ' if near else ' jmp ')+raw]
            else:
                near_call=-2048<=(labels['native_dual_delay_0']-labels[name]-2)//2<=2047
                near_jump=-2048<=(labels[raw]-(labels[name]+(2 if near_call else 4))-2)//2<=2047
                delay=padding-(3 if near_call else 4)-4-(2 if near_jump else 3)
                body=[(' rcall ' if near_call else ' call ')+'native_dual_delay_'+str(delay),
                    (' rjmp ' if near_jump else ' jmp ')+raw]
            next_b[name]=body;blocks[name]=body
            if body!=b_headers.get(name):changed=True
        b_headers=next_b
        if not changed:break
    else:raise AssertionError('Dual row layout did not converge')
    code=[stock_code,'.section .text']
    order=raw_order+['native_dual_a_'+str(fid) for fid in a_ids]+list(single_headers)+list(b_headers)
    for name in order:code+=['.global '+name,name+':',*blocks[name]]
    for n in range(80,-1,-1):code+=['native_dual_delay_'+str(n)+':',' nop' if n else ' ret']
    blank=next(i for i,f in enumerate(functions) if not f['points'])
    code+=['.global po_mac_row_0','.set po_mac_row_0,native_single_row_'+str(blank)]
    source=out/'mac_rows.inc';source.write_text('\n'.join(code)+'\n')
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-x','assembler',
        '-Wl,-e,po_mac_row_0',str(source),'-o',str(out/'rows.elf')],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(out/'rows.elf'),str(out/'rows.bin')],check=True)
    program,symbols=load(out/'rows.elf')
    # Record final pointers and timings; the linked pixel/ABI test follows in
    # test_native_mac_dual_rows.py, independently of the compiler's planner.
    entries=[]
    for r in recipes:
        if r['mode']=='dual':
            i,j=(e[0] for e in r['entries']);a_name='native_dual_a_'+str(i);b_name=pair_names[(i,j)]
        else:a_name='native_single_row_'+str(r['entries'][0][0]);b_name=None
        entries.append(dict(**r,a_entry=a_name,b_entry=b_name))
    (out/'recipes.json').write_text(json.dumps(entries)+'\n')
    report=dict(component_only=True,runtime_integrated=False,pixel_test_passed=False,
        functions=len(functions),stock_functions=len(stock_ids),fast_functions=len(fast),
        dual_pairs=len(pairs),a_entries=len(a_ids),b_entries=len(b_headers),
        drawing_bytes=(out/'rows.bin').stat().st_size,raw_plan=stats,
        max_dual_stores=a.max_dual_stores,recipes_converted_to_composite=converted,
        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        geometry_sha256=hashlib.sha256((a.geometry/'validation.json').read_bytes()).hexdigest())
    (out/'compile.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
