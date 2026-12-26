#!/usr/bin/env python3
"""Statically translate executed-ROM $C890 graphics control flow to native C.

There is no runtime opcode fetch/dispatch. Only this bounded routine's reachable
official instructions are accepted. Overlapping helper entries share one C
function. The target still needs a persistent working/visible OAM frontend.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from disasm_6502 import OPS
from extract_chr_graphics import read_ines

ROOT=Path(__file__).resolve().parents[1]
ROM_SHA='0435f6d9bcfeb474a592c3a950530a99c03a6f6cacff793dc88f822bb8cc6952'
BRANCH={'BEQ':'s->nz==0','BNE':'s->nz!=0','BMI':'s->nz&128',
        'BPL':'!(s->nz&128)','BCC':'!s->carry','BCS':'s->carry'}


def compact(source,groups):
    """Keep CPU registers local and fold proven straight-line repetitions.

    A repeat may have external entries only at complete-copy boundaries.
    Affine operands must be absolute OAM addresses, all in the same page;
    absolute-indexed instructions retain their original nonwrapping behavior.
    The loop counter is native bookkeeping and never changes 6502 flags.
    """
    registers=('a','x','y','nz','carry')
    source=re.sub(r's->(a|x|y|nz|carry)\b',lambda match:match[1],source)
    save=''.join('s->'+name+'='+name+';' for name in registers)
    restore=''.join(name+'=s->'+name+';' for name in registers)
    source=source.replace('    u8 *r=s->ram;u8 v;u16 sum;',
        '    u8 *r=s->ram;u8 v,repeat,offset;u16 sum;u8 '+','.join(name+'=s->'+name for name in registers)+';')
    source=source.replace('    return;','    '+save+'return;')
    source=re.sub(r'^(    )(oam_[0-9a-f]+\(s,\d+\);OAM_CHECK\(\);)$',
                  lambda match:match[1]+save+match[2]+restore,source,flags=re.M)
    labels=list(re.finditer(r'^L([0-9a-f]{4}):[^\n]*\n',source,re.M))
    statements={}
    for index,label in enumerate(labels):
        end=labels[index+1].start() if index+1<len(labels) else len(source)
        statements[int(label[1],16)]=source[label.end():end].splitlines()[0].strip()
    edits=[]
    records=[]
    controls=set(BRANCH)|{'JSR','JMP','RTS'}
    for group in groups:
        code=group['code']
        pcs=sorted(code)
        leaders=set(group['roots'])
        for pc,(op,mode,size,value) in code.items():
            if op=='JMP':leaders.add(value)
            elif op in BRANCH:leaders.add((pc+size+(value if value<128 else value-256))&65535)
        index=0
        while index<len(pcs):
            best=None
            for period in range(3,25):
                if index+2*period>len(pcs):break
                first=pcs[index:index+period]
                second=pcs[index+period:index+period*2]
                if any(code[pc][0] in controls for pc in first+second):continue
                deltas=[]
                valid=True
                for left,right in zip(first,second):
                    a,b=code[left],code[right]
                    if a[:3]!=b[:3]:valid=False;break
                    delta=b[3]-a[3]
                    if delta and not(a[1]=='abs' and 512<=a[3]<768 and 512<=b[3]<768 and abs(delta)==4):
                        valid=False;break
                    deltas.append(delta)
                if not valid:continue
                steps={delta for delta in deltas if delta}
                if len(steps)>1:continue
                step=next(iter(steps),0)
                copies=0
                while index+(copies+1)*period<len(pcs):
                    block=pcs[index+copies*period:index+(copies+1)*period]
                    previous=pcs[index+copies*period-1] if copies else None
                    if previous is not None and previous+code[previous][2]!=block[0]:break
                    if any(left+code[left][2]!=right for left,right in zip(block,block[1:])):break
                    if any(pc in leaders for pc in block[1:]):break
                    valid=True
                    for position,pc in enumerate(block):
                        instruction=code[pc]
                        base=code[first[position]]
                        wanted=base[3]+deltas[position]*copies
                        if instruction[:3]!=base[:3] or instruction[3]!=wanted or (deltas[position] and not 512<=wanted<768):
                            valid=False;break
                    if not valid:break
                    copies+=1
                if copies<2 or copies*period<15:continue
                end_index=index+copies*period
                if pcs[end_index-1]+code[pcs[end_index-1]][2]!=pcs[end_index]:continue
                entries=sum(pcs[index+copy*period] in leaders for copy in range(copies))
                saving=copies*period-period-entries*2-4
                if saving>0 and (best is None or saving>best[0]):
                    best=(saving,period,copies,deltas,step)
            if best is None:
                index+=1
                continue
            saving,period,copies,deltas,step=best
            start=pcs[index]
            end=pcs[index+period*copies]
            lines=[f'/* Proven ROM repeat at ${start:04X}: {copies} copies of {period} instructions. */']
            for copy in range(copies):
                pc=pcs[index+copy*period]
                if copy==0 or pc in leaders:
                    lines += [f'L{pc:04x}:',f'    repeat={copies-copy};offset={(abs(step)*copy)};goto R{start:04x};']
            lines.append(f'R{start:04x}:')
            for position,pc in enumerate(pcs[index:index+period]):
                statement=statements[pc]
                if deltas[position]:
                    key=f's->oam[{code[pc][3]-512}]'
                    assert key in statement,(hex(pc),statement)
                    sign='+' if step>0 else '-'
                    statement=statement.replace(key,f's->oam[{code[pc][3]-512} {sign} offset]')
                lines.append('    '+statement)
            if step:lines.append(f'    offset+={abs(step)};')
            lines.append(f'    if(--repeat)goto R{start:04x};goto L{end:04x};')
            edits.append((start,end,'\n'.join(lines)+'\n'))
            records.append(dict(start=hex(start),end=hex(end),period=period,copies=copies,
                                OAM_operand_step=step,source_instructions=period*copies))
            index+=period*copies
    for start,end,replacement in reversed(edits):
        begin=re.search(rf'^L{start:04x}:',source,re.M).start()
        finish=re.search(rf'^L{end:04x}:',source,re.M).start()
        source=source[:begin]+replacement+source[finish:]
    return source,records


def graph(memory):
    pending=[0xc890]
    roots={}
    while pending:
        root=pending.pop()
        if root in roots:
            continue
        todo=[root]
        instructions={}
        while todo:
            pc=todo.pop()
            if pc in instructions:
                continue
            assert 0xc88b<=pc<=0xd857,('Unexpected code address',hex(pc))
            op,mode,size=OPS[memory[pc]]
            value=int.from_bytes(memory[pc+1:pc+size],'little')
            instructions[pc]=(op,mode,size,value)
            if op=='JSR':
                pending.append(value)
                todo.append(pc+size)
            elif op=='JMP':
                assert mode=='abs'
                todo.append(value)
            elif op=='RTS':
                pass
            elif op in BRANCH:
                todo.extend((pc+size,(pc+size+(value if value<128 else value-256))&65535))
            else:
                todo.append(pc+size)
        roots[root]=instructions
    groups=[]
    for root,code in sorted(roots.items()):
        matches=[g for g in groups if set(g['code'])&set(code)]
        merged=dict(roots=[root],code=dict(code))
        for group in matches:
            merged['roots']+=group['roots']
            for pc,instruction in group['code'].items():
                assert pc not in merged['code'] or merged['code'][pc]==instruction
                merged['code'][pc]=instruction
            groups.remove(group)
        merged['roots'].sort()
        groups.append(merged)
    return roots,sorted(groups,key=lambda group:group['roots'][0])


def address(mode,value):
    if mode in ('zp','abs'):
        return hex(value)
    if mode=='abx':
        return f'(u16)({hex(value)} + s->x)'
    if mode=='aby':
        return f'(u16)({hex(value)} + s->y)'
    if mode=='zpx':
        return f'(u8)({value}+s->x)'
    if mode=='iny':
        return f'(u16)(oam_pointer(s,{hex(value)})+s->y)'
    raise ValueError((mode,value))


def read(mode,value):
    if mode=='imm':
        return str(value)
    if mode in ('zp','abs') and value<0x2000:
        offset=value&2047
        if 512<=offset<768:
            return f's->oam[{offset-512}]'
        return f'oam_ram_read(s,{hex(offset)})'
    if mode in ('abx','aby') and 512<=value<768:
        return f'oam_index_read(s,{value-512},s->{"x" if mode=="abx" else "y"})'
    return f'oam_read(s,{address(mode,value)})'


def store(mode,value,expression):
    if mode in ('zp','abs') and value<0x2000:
        offset=value&2047
        if 512<=offset<768:
            return f's->oam[{offset-512}]={expression};'
        return f'oam_ram_write(s,{hex(offset)},{expression});'
    if mode in ('abx','aby') and 512<=value<768:
        return f'oam_index_write(s,{value-512},s->{"x" if mode=="abx" else "y"},{expression});'
    return f'oam_write(s,{address(mode,value)},{expression});'


def may_fail(mode,value,writing=False):
    # Only omit checks when the addressing mode proves the complete range
    # belongs to retained RAM/OAM (also in the packed implementation), or to
    # the valid read-only ROM window. Indirect script pointers stay checked.
    if mode=='imm':return False
    if mode in ('zp','zpx','zpy'):return False
    if mode in ('abx','aby') and 512<=value<768:return False
    if mode=='abs' and value<0x2000:
        a=value&2047
        return not(a<256 or 512<=a<1024 or 0x4d0<=a<0x600)
    if not writing and mode in ('abs','abx','aby') and 0x8000<=value<=0xff00:
        return False
    return True


def generate(memory):
    roots,groups=graph(memory)
    owners={root:group['roots'][0] for group in groups for root in group['roots']}
    code=['/* Generated by tools/generate_native_oam.py from original Rev-A ROM. */',
          '/* Native C control flow; no opcode interpreter or runtime ROM code copy. */']
    for group in groups:
        code.append(f'static void oam_{group["roots"][0]:04x}(PO_OamCPU *s,u8 entry);')
    for group in groups:
        entries=group['roots']
        code+=['',f'static void oam_{entries[0]:04x}(PO_OamCPU *s,u8 entry){{','    u8 *r=s->ram;u8 v;u16 sum;']
        code.append('    OAM_WATCH();')
        if len(entries)==1:
            code.append(f'    (void)entry;goto L{entries[0]:04x};')
        else:
            for index,root in enumerate(entries[:-1]):
                code.append(f'    if(entry=={index})goto L{root:04x};')
            code.append(f'    goto L{entries[-1]:04x};')
        for pc,(op,mode,size,value) in sorted(group['code'].items()):
            code.append(f'L{pc:04x}: /* {op} {mode} {value:04X} */')
            target=None
            check='OAM_CHECK();' if may_fail(mode,value) else ''
            if op in ('LDA','LDX','LDY'):
                reg={'LDA':'a','LDX':'x','LDY':'y'}[op]
                statement=f's->nz=s->{reg}=(u8)({read(mode,value)});'+check
            elif op in ('STA','STX','STY'):
                reg={'STA':'a','STX':'x','STY':'y'}[op]
                statement=store(mode,value,'s->'+reg)+('OAM_CHECK();' if may_fail(mode,value,True) else '')
            elif op in ('TXA','TYA','TAX','TAY'):
                source,destination=op[1].lower(),op[2].lower()
                statement=f's->nz=s->{destination}=s->{source};'
            elif op in ('INX','INY','DEX','DEY'):
                reg=op[-1].lower()
                statement=f's->nz={"++" if op.startswith("IN") else "--"}s->{reg};'
            elif op in ('AND','ORA','EOR'):
                symbol={'AND':'&','ORA':'|','EOR':'^'}[op]
                statement=f'v={read(mode,value)};'+check+f's->nz=(s->a{symbol}=v);'
            elif op in ('CMP','CPY','CPX'):
                reg={'CMP':'a','CPX':'x','CPY':'y'}[op]
                statement=f'v={read(mode,value)};'+check+f's->carry=s->{reg}>=v;s->nz=(u8)(s->{reg}-v);'
            elif op in ('ADC','SBC'):
                statement=f'v={read(mode,value)};'+check
                operand='v' if op=='ADC' else '(u8)(v^255)'
                statement+=f'sum=(u16)s->a+{operand}+s->carry;s->carry=sum>255;s->nz=s->a=(u8)sum;'
            elif op in ('CLC','SEC'):
                statement='s->carry='+('0;' if op=='CLC' else '1;')
            elif op=='DEC':
                statement=f'v=(u8)({read(mode,value)}-1);'+check
                statement+=store(mode,value,'v')+('OAM_CHECK();' if may_fail(mode,value,True) else '')+'s->nz=v;'
            elif op=='JSR':
                owner=owners[value]
                entry=next(g['roots'].index(value) for g in groups if value in g['roots'])
                statement=f'oam_{owner:04x}(s,{entry});OAM_CHECK();'
            elif op=='RTS':
                code.append('    return;')
                continue
            elif op=='JMP':
                target=value
                statement=''
            elif op in BRANCH:
                target=(pc+size+(value if value<128 else value-256))&65535
                watch='OAM_WATCH();' if target<=pc else ''
                statement=f'if({BRANCH[op]}){{{watch}goto L{target:04x};}}'
                target=None
            else:
                raise ValueError((hex(pc),op,mode))
            if statement:
                code.append('    '+statement)
            destination=target if target is not None else pc+size
            assert destination in group['code'],(hex(pc),hex(destination))
            # Explicit edges prevent accidental fallthrough across disjoint
            # helper ranges and preserve the ROM's wrapped branch targets.
            watch='OAM_WATCH();' if destination<=pc else ''
            code.append(f'    {watch}goto L{destination:04x};')
        code.append('}')
    source,folds=compact('\n'.join(code)+'\n',groups)
    return source,roots,groups,folds


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=ROOT/'src/PunchOutNativeOAM.inc')
    p.add_argument('--report',type=Path,default=ROOT/'build/native-oam-lift-v49/translation.json')
    a=p.parse_args()
    raw=(ROOT/'assets/punchout.nes').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==ROM_SHA
    rom=read_ines(ROOT/'assets/punchout.nes')
    memory=bytearray(65536)
    memory[0xa000:]=rom.prg[13*8192:]
    source,roots,groups,folds=generate(memory)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(source)
    a.report.parent.mkdir(parents=True,exist_ok=True)
    unique={pc:ins for group in groups for pc,ins in group['code'].items()}
    report=dict(generated=True,runtime_integrated=False,ship_eligible=False,
        ROM_sha256=ROM_SHA,output_sha256=hashlib.sha256(source.encode()).hexdigest(),
        reachable_instructions=len(unique),helper_roots=[hex(r) for r in sorted(roots)],
        groups=[dict(entries=[hex(r) for r in g['roots']],instructions=len(g['code'])) for g in groups],
        native_register_locals=True,proven_repeats=folds,
        opcode_counts=dict(Counter(ins[0] for ins in unique.values())),
        source_bindings={str(Path(__file__).resolve()):hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                         str((ROOT/'tools/disasm_6502.py').resolve()):hashlib.sha256((ROOT/'tools/disasm_6502.py').read_bytes()).hexdigest()})
    a.report.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_bindings','opcode_counts')},indent=2))


if __name__=='__main__':
    main()
