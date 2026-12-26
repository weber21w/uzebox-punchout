#!/usr/bin/env python3
"""Share native row tails and execute every linked AVR entry for exact pixels.

Color loads still use fixture addresses; this measures and verifies the drawing
code only. Native Y adjustments and color-load order must remain intact.
"""
import argparse,hashlib,json,random,re,subprocess
from collections import Counter
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from mac_row_compiler import _emit,factor_rows,compact_layout,trim_delay_ladders,rebalance_linker_relaxation
from test_native_mac_composite_rows import REGS

ROOT=Path(__file__).resolve().parents[1]

def borrow_legacy(functions):
    """Keep proven legacy entries and borrow their raw drawing subroutines."""
    source=(ROOT/'build/triplet-mac-victory-fixed/mac_rows.inc').read_text().splitlines()
    blocks={};name=None
    for line in source[source.index('.section .text')+1:]:
        if not line.strip() or line.startswith('.'):continue
        if line.endswith(':'):name=line[:-1];blocks[name]=[]
        else:blocks[name].append(line)
    names=list(blocks);aliases={}
    for i,name in enumerate(names):
        if not blocks[name]:aliases[name]=next(n for n in names[i+1:] if blocks[n])
    def canonical(n):return aliases.get(n,n)
    def target(line):return canonical(line.split()[1])
    def reachable(roots):
        result=set();todo=list(roots)
        while todo:
            n=canonical(todo.pop())
            if n in result or n.startswith('po_local_'):continue
            result.add(n)
            todo.extend(target(line) for line in blocks[n] if line.strip().startswith(('call ','rcall ','jmp ','rjmp ')))
        return result
    roots={canonical('po_mac_row_'+str(f['legacy_row'])) for f in functions if f['legacy_row'] is not None}
    roots.add(canonical('po_mac_row_0'));keep=reachable(roots)
    def drawing(n,seen=()):
        if n in seen or n.startswith('po_local_'):return None
        stores=[];clocks=0
        for line in blocks[n]:
            op=line.split()[0]
            if op=='std':
                m=re.fullmatch(r'\s*std Y\+(\d+),r(\d+)',line);assert m,line
                stores.append((int(m[1]),int(m[2])));clocks+=2
            elif op=='nop':clocks+=1
            elif op=='ret':return tuple(stores),clocks+4
            elif op in ('call','rcall','jmp','rjmp'):
                child=drawing(target(line),seen+(n,))
                if child is None:return None
                stores.extend(child[0]);clocks+=child[1]+dict(call=4,rcall=3,jmp=3,rjmp=2)[op]
                if op in ('jmp','rjmp'):return tuple(stores),clocks
            else:raise AssertionError(line)
        raise AssertionError(('Unterminated legacy block',n))
    candidates=[]
    for n in sorted(keep):
        if n.startswith('po_mac_row_'):continue
        d=drawing(n)
        if d and len(d[0])>=3 and len(set(d[0]))==len(d[0]):candidates.append((n,*d))
    entries={};mapping={};calls=0;translated=0;saved=0
    for index,f in enumerate(functions):
        if f['legacy_row'] is not None:
            mapping[index]=canonical('po_mac_row_'+str(f['legacy_row']));continue
        n='po_mac_row_'+str(1133+index);mapping[index]=n
        original=[op for op in f['ops'] if op.strip() not in ('nop','ret')]
        available=75-f['minimum_clocks'];body=[];at=0
        while at<len(original):
            if not original[at].strip().startswith('std '):body.append(original[at]);at+=1;continue
            start=at
            while at<len(original) and original[at].strip().startswith('std '):at+=1
            remaining={tuple(map(int,re.fullmatch(r'\s*std Y\+(\d+),r(\d+)',op).groups())) for op in original[start:at]}
            while True:
                best=None
                for label,points,clocks in candidates:
                    first=points[0]
                    shifts={x-first[0] for x,reg in remaining if reg==first[1]}
                    for shift in shifts:
                        if abs(shift)>63:continue
                        covered={(x+shift,reg) for x,reg in points}
                        if not covered<=remaining:continue
                        overhead=4+clocks-2*len(points)+(4 if shift else 0)
                        gain=2*len(points)-4-(4 if shift else 0)
                        if gain<=0 or overhead>available:continue
                        key=(gain,-overhead,-abs(shift),label)
                        if best is None or key>best[0]:best=(key,label,shift,covered,overhead)
                if best is None:break
                key,label,shift,covered,overhead=best
                if shift:body.append(f' {"adiw" if shift>0 else "sbiw"} r28,{abs(shift)}')
                body.append(' call '+label)
                if shift:body.append(f' {"sbiw" if shift>0 else "adiw"} r28,{abs(shift)}')
                calls+=1;translated+=bool(shift);saved+=key[0];available-=overhead;remaining-=covered
            body.extend(f' std Y+{x},r{reg}' for x,reg in sorted(remaining))
        # CALLs are charged at their far cost; layout relaxes and restores any
        # recovered clocks to the row's delay. Near-full rows use direct RET.
        minimum=f['minimum_clocks']+(75-f['minimum_clocks']-available)
        if minimum<=75:body.append(' jmp po_mac_delay_'+str(77-minimum-3))
        else:body.extend([' nop']*(77-minimum)+[' ret'])
        # A far JMP costs three clocks. A minimum75 row needs a nearby RJMP.
        if minimum==75:body[-1]=' rjmp po_mac_delay_0'
        entries[n]=body
    code=['.section .text']
    for n in names:
        if n not in keep:continue
        body=[]
        for line in blocks[n]:
            line=re.sub(r'po_local_\d+_(\d+)',r'po_mac_delay_\1',line)
            if line.strip().startswith(('call ','rcall ','jmp ','rjmp ')) and 'po_mac_delay_' not in line:
                line=' '+line.split()[0]+' '+canonical(line.split()[1])
            body.append(line)
        code+=[n+':',*body]
    for n,body in entries.items():code+=[n+':',*body]
    for delay in range(80,-1,-1):code+=['po_mac_delay_'+str(delay)+':',' nop' if delay else ' ret']
    code=compact_layout(code,group_bytes=6800,center_ladders=True)
    code,trim=trim_delay_ladders(code)
    for index,n in mapping.items():code+=['.global native_mac_row_'+str(index),'.set native_mac_row_'+str(index)+','+n]
    if canonical('po_mac_row_0')!='po_mac_row_0':code+=['.global po_mac_row_0','.set po_mac_row_0,'+canonical('po_mac_row_0')]
    return code,dict(legacy_entries=len(roots),borrowable_helpers=len(candidates),borrowed_calls=calls,
        translated_calls=translated,inline_bytes_removed=saved),trim

def grouped_stores(functions):
    """Expose shared stores without crossing any Y or color-load barrier."""
    runs=[];recipes=[]
    for function in functions:
        recipe=[];at=0
        while at<len(function):
            if not function[at].strip().startswith('std '):recipe.append(function[at]);at+=1;continue
            start=at
            while at<len(function) and function[at].strip().startswith('std '):at+=1
            recipe.append(len(runs));runs.append(function[start:at])
        recipes.append(recipe)
    ordered=[None]*len(runs)
    def group(indices,remaining,suffix=()):
        if not indices:return
        counts=Counter(op for i in indices for op in remaining[i])
        if not counts:
            for i in indices:ordered[i]=suffix
            return
        op=max(counts,key=lambda op:(counts[op],op))
        yes=[i for i in indices if op in remaining[i]];no=[i for i in indices if op not in remaining[i]]
        for i in yes:remaining[i].remove(op)
        group(yes,remaining,(op,)+suffix);group(no,remaining,suffix)
    group(list(range(len(runs))),[set(run) for run in runs])
    return [tuple(op for part in recipe for op in (ordered[part] if isinstance(part,int) else (part,))) for recipe in recipes]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--catalog',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--reuse-legacy',action='store_true')
    p.add_argument('--steps',type=int,default=120);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    source=a.catalog/'functions.json';functions=json.loads(source.read_text());ordinary=[];heavy=[]
    for index,f in enumerate(functions):
        ops=tuple(op for op in f['ops'] if op.strip() not in ('nop','ret'))
        assert all(op.strip().startswith(('std ','adiw ','sbiw ','lds ')) for op in ops)
        assert 2*len(ops)+4==f['minimum_clocks']
        (ordinary if len(ops)<=35 else heavy).append((index,ops))
    if a.reuse_legacy:code,stats,trim=borrow_legacy(functions)
    else:
        code,stats=_emit(grouped_stores([ops for index,ops in ordinary]),(),extended=True)
        code=factor_rows(code,min_stores=3,max_steps=a.steps,protect_register_state=True)
        code=factor_rows(code,min_stores=2,max_steps=a.steps,helper_prefix='po_mac_pair_',
            call_bytes=2,call_cycles=8,protect_register_state=True)
        code=compact_layout(code,group_bytes=6800,center_ladders=True)
        code,trim=trim_delay_ladders(code)
        code,trim['post_trim_relaxation']=rebalance_linker_relaxation(code)
        code=[re.sub(r'po_mac_row_(\d+)',lambda m:'native_mac_row_'+str(ordinary[int(m[1])][0]),line) for line in code]
        for index,ops in heavy:
            code+=['.global native_mac_row_'+str(index),'native_mac_row_'+str(index)+':',
                *ops,*([' nop']*(77-4-2*len(ops))),' ret']
        # Retain the conventional blank symbol for later video integration.
        blank=next(i for i,f in enumerate(functions) if not f['points'])
        code+=['.global po_mac_row_0','.set po_mac_row_0,native_mac_row_'+str(blank)]
    assembly=a.output/'mac_rows.inc';assembly.write_text('\n'.join(code)+'\n')
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-x','assembler',
        '-Wl,-e,native_mac_row_0',str(assembly),'-o',str(a.output/'rows.elf')],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(a.output/'rows.elf'),str(a.output/'rows.bin')],check=True)
    program,symbols=load(a.output/'rows.elf');rng=random.Random(0x4691517);cases=0
    for index,f in enumerate(functions):
      for trial in range(4):
        mem=bytearray(rng.randbytes(65536));palette=rng.randbytes(256);target=0x900
        mem[0x100:0x200]=palette;before=bytes(mem)
        registers={reg:palette[color] for color,reg in REGS.items()}
        if trial&1:registers[16]^=0x86
        registers.update({28:target&255,29:target>>8})
        _,cycles,_,writes,reads=run(program,symbols['native_mac_row_'+str(index)],mem,0,0,0,0,
            registers=registers,preserved_registers=tuple(i for i in range(32) if i!=21))
        assert cycles==77,(index,cycles)
        expected=bytearray(before[target:target+224]);addresses=set()
        for x,color,lookup in f['points']:
            expected[x]=palette[color] if lookup else registers[REGS[color]];addresses.add(target+x)
        assert mem[target:target+224]==expected,(index,'pixels')
        assert set(writes)==addresses,(index,'write mask')
        assert all(0x100<=address<0x200 for address in reads)
        cases+=1
    report=dict(passed=True,component_only=True,runtime_integrated=False,lookup_addresses_fixture=True,
        functions=len(functions),cases=cases,row_clocks=77,drawing_bytes=(a.output/'rows.bin').stat().st_size,
        baseline_drawing_bytes=18660,reuses_legacy=a.reuse_legacy,compiler_plan=stats,delay_trim=trim,
        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        assembly_sha256=hashlib.sha256(assembly.read_bytes()).hexdigest(),
        executable_sha256=hashlib.sha256((a.output/'rows.elf').read_bytes()).hexdigest())
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
