"""Compare linked AVR packed-RAM helpers with the prior C build and RAM map.

Interpret the small linked instruction subset, rather than a second copy of
the assembly algorithm. Exercise every u16 address, ABI preservation, memory
accesses and cycle counts, including invalid-address holes and wraparound.
"""
from pathlib import Path
import json,re,subprocess,sys
from avr_tools import tool

R=Path(__file__).resolve().parents[1];O=R/'default/playable'
before=Path(sys.argv[1])

def load(path):
    dis=subprocess.check_output([tool('avr-objdump'),'-d',str(path)],text=True)
    program={};symbols={}
    for line in dis.splitlines():
        m=re.match(r'([0-9a-f]+) <([^>]+)>:',line)
        if m:symbols[m[2]]=int(m[1],16)
        m=re.match(r'\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s+)+)\s*([a-z]+)\s*(.*)',line)
        if m:program[int(m[1],16)]=(m[3],m[4],len(m[2].split()))
    return program,symbols

def run(program,pc,address,base,value):
    regs=[(i*19+7)&255 for i in range(32)];regs[1]=0
    regs[24:26]=[base&255,base>>8];regs[22:24]=[address&255,address>>8];regs[20]=value
    initial=regs[:];carry=zero=0;cycles=0;calls=[];stack=[];accesses=[]
    def rn(s):return int(s.strip()[1:])
    for _ in range(100):
        op,args,n=program[pc];pc+=n;cycles+=1
        a=args.split(';')[0].strip().split(',');a=[x.strip() for x in a]
        target=lambda:int(re.search(r';\s*0x([0-9a-f]+)',args)[1],16)
        if op in ('ldi','mov','movw'):
            d=rn(a[0])
            if op=='ldi':regs[d]=int(a[1],0)
            elif op=='mov':regs[d]=regs[rn(a[1])]
            else:regs[d:d+2]=regs[rn(a[1]):rn(a[1])+2]
        elif op in ('cpi','cpc','subi','sbci','add','adc'):
            d=rn(a[0]);left=regs[d]
            right=regs[rn(a[1])] if op in ('cpc','add','adc') else int(a[1],0)
            incoming=carry if op in ('cpc','sbci','adc') else 0
            v=left+right+incoming if op in ('add','adc') else left-right-incoming
            carry=int(v>255) if op in ('add','adc') else int(v<0)
            zero=int((v&255)==0) and (zero if op in ('cpc','sbci') else 1)
            if op not in ('cpi','cpc'):regs[d]=v&255
        elif op in ('tst','and'):
            v=regs[rn(a[0])]
            if op=='and':v&=regs[rn(a[1])];regs[rn(a[0])]=v
            zero=int(v==0)
        elif op in ('clr','eor'):
            d=rn(a[0]);regs[d]=0 if op=='clr' else regs[d]^regs[rn(a[1])];zero=int(regs[d]==0)
        elif op in ('clc','sec'):carry=int(op=='sec')
        elif op in ('breq','brne','brcs','brcc'):
            taken={'breq':zero,'brne':not zero,'brcs':carry,'brcc':not carry}[op]
            if taken:pc=target();cycles+=1
        elif op in ('rjmp','jmp'):pc=target();cycles+=1 if op=='rjmp' else 2
        elif op in ('call','rcall'):
            calls.append(pc);pc=target();cycles+=3 if op=='call' else 2
        elif op=='ret':
            cycles+=3
            if not calls:break
            pc=calls.pop()
        elif op=='push':stack.append(regs[rn(a[0])]);cycles+=1
        elif op=='pop':regs[rn(a[0])]=stack.pop();cycles+=1
        elif op in ('ld','st'):
            pair=28 if ('Y' in a) else 30
            at=regs[pair]+256*regs[pair+1];cycles+=1
            if op=='ld':regs[rn(a[0])]=(at*37+(at>>8)*11+93)&255;accesses.append(('read',at))
            else:accesses.append(('write',at,regs[rn(a[1])]))
        else:raise AssertionError((hex(pc-n),op,args))
    else:raise AssertionError('unterminated helper')
    assert not stack
    assert all(regs[i]==initial[i] for i in (*range(2,18),28,29)),('ABI',address)
    assert regs[1]==0
    return regs[24],accesses,cycles

old,osym=load(before);new,nsym=load(O/'Playable.elf')
newread=nsym[next(s for s in nsym if s=='PO_PackedRead' or s.startswith('PO_PackedRead.'))]
newwrite=nsym[next(s for s in nsym if s=='PO_PackedWrite' or s.startswith('PO_PackedWrite.'))]
oldread=osym[next(s for s in osym if s.startswith('PO_PackedRead.'))]
oldwrites=sorted(set(v for s,v in osym.items() if s.startswith('PO_PackedWrite.')))
stats={};cases=0
for base in (0x100,0x953,0xff80):
    for address in range(65536):
        index=address if address<0x100 else address-0x200 if 0x300<=address<0x400 else address-0x2d0 if 0x4d0<=address<0x600 else None
        at=(base+index)&65535 if index is not None else None
        group='zero_page' if address<0x100 else 'page3' if 0x300<=address<0x400 else 'workspace' if index is not None else 'invalid'
        for name,entry,value in [('read',oldread,0),*[(f'write{i}',a,(address*13+base)&255) for i,a in enumerate(oldwrites)]]:
            expected=run(old,entry,address,base,value)
            actual=run(new,newread if name=='read' else newwrite,address,base,value)
            assert actual[1]==expected[1] and (name!='read' or actual[0]==expected[0]),(name,hex(base),hex(address),expected,actual)
            assert actual[1]==([] if at is None else [('read',at)] if name=='read' else [('write',at,value)])
            key=name+':'+group
            bounds=stats.setdefault(key,dict(old_min=999,old_max=0,new_min=999,new_max=0))
            for prefix,result in [('old',expected),('new',actual)]:
                bounds[prefix+'_min']=min(bounds[prefix+'_min'],result[2]);bounds[prefix+'_max']=max(bounds[prefix+'_max'],result[2])
            cases+=1
report=dict(passed=True,cases=cases,addresses=65536,bases=3,cycles_exclude_outer_call=True,cycle_counts=stats)
(O/'packed-ram-assembly-validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
