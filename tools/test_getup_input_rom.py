"""Check the compact get-up input prototype against executed ROM $B457.

Boundary cases isolate input/pose/decay logic. AA96 (graphics submission) is
stubbed only for those cases; refill code and tables execute normally.
Optional full-NMI traces sample the same logic during uninterrupted Kaiser
knockdowns. This does not validate integration into the shipping port.
"""
import argparse, hashlib, itertools, json, random, subprocess
from pathlib import Path
from screen_capture import Memory, CPU, rom

R=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--traces',action='store_true')
args=parser.parse_args()
O=R/'build/getup-input';O.mkdir(parents=True,exist_ok=True)
sources=[R/'src/PunchOutGetupInput.c',R/'src/PunchOutGetupInput.h']
digest=lambda:hashlib.sha256(b''.join(p.read_bytes() for p in sources)).hexdigest()
source=digest()
(O/'harness.c').write_text(r'''
#include <stdio.h>
#include <string.h>
#include "PunchOutGetupInput.h"
int main(void){unsigned a[10];u8 z[256];PO_GetupInput s;
while(scanf("%u%u%u%u%u%u%u%u%u%u",a,a+1,a+2,a+3,a+4,a+5,a+6,a+7,a+8,a+9)==10){
memset(z,0,sizeof z);s.remaining=a[0];s.decay=a[1];s.pose=a[2];
z[0xCF]=a[3];z[0x60]=a[4];z[0xD4]=a[5];z[0xD6]=a[6];z[0xD5]=a[7];z[0xD7]=a[8];
u8 r=PO_GetupInput_Frame(&s,z,a[9]);
printf("%u %u %u %u %u %u\n",s.remaining,s.decay,s.pose,z[0xD5],z[0xD7],r);
}return 0;}
''')
exe=O/'input.exe'
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-I'+str(R/'default/playable/host-test'),'-I'+str(R/'src'),str(O/'harness.c'),str(sources[0]),'-o',str(exe)],check=True)
addresses=(0x3C3,0x3C4,0x70,0xCF,0x60,0xD4,0xD6,0xD5,0xD7,0x5D2)
outputs=(0x3C3,0x3C4,0x70,0xD5,0xD7)
cases=[];expected=[];labels=[]
def add(before,after,label,draw=None):
    cases.append(tuple(before[a] for a in addresses))
    event=(1 if (not before[0x60] and after[0x60]==0x81 if draw is None else draw) else 0)
    if before[0xCF] and before[0x3C3]==1 and (before[0xD5]|before[0xD7])&128:event|=2
    expected.append(tuple(after[a] for a in outputs)+(event,));labels.append(label)

rng=random.Random(0xB457)
for match in range(14):
    m=Memory();m[1]=match;c=CPU(m);c.call(0xAAE5)
    m[0xAA96:0xAA97]=b'\x60'
    # Every remaining/pending byte, plus dense gate/queue/decay boundaries.
    rows=[(n,rng.randrange(256),rng.choice((0x3A,0x43,0x44,0x48)),rng.choice((0,1)),rng.choice((0,0x81)),rng.randrange(2),rng.randrange(2),rng.choice((0,1,128,129)),rng.choice((0,1,128,129)),rng.choice((0,1,14,255))) for n in range(256)]
    rows += [(n,t,p,g,b,0,0,left,right,14) for n,t,p,g,b,left,right in itertools.product((0,1,4,5,7,127,128,129,132,133,255),(0,1,14,255),(0x3A,0x43),(0,1),(0,0x81),(0,129),(0,129))]
    for i,row in enumerate(rows):
        for a,v in zip(addresses,row):m[a]=v
        m[0xC1]=0x9D;m[0x3C1]=2;m[0x36]=0
        before=bytes(m[:2048]);c.call(0xB457);add(before,bytes(m[:2048]),f'unit:{match}:{i}')
print('ROM boundary cases:',len(cases),flush=True)
unit_count=len(cases);traces=[]
if args.traces:
    from nes_fight_reference import NesFight
    import fuzz_fight_states as f
    for start in (400,512,520,560):
        nes=NesFight(1,f.entry_for(1,'one-health'));step=nes.cpu.step
        pending=None;depth=None;tick=0;events=[];count=0;draw=False
        def trace():
            global pending,depth,count,draw
            c=nes.cpu;m=nes.m
            if c.pc==0xB457:
                pending=bytes(m[:2048]);depth=c.depth;draw=False
            if pending is not None and c.pc==0xAA96:draw=True
            if pending is not None and m[c.pc]==0x60 and c.depth==depth:
                after=bytes(m[:2048]);add(pending,after,f'trace:{start}:{tick}',draw);count+=1
                if pending[0xCF] and pending[0x3C3]==1 and (pending[0xD5]|pending[0xD7])&128:events.append(tick)
                pending=None
            return step()
        nes.cpu.step=trace
        for tick in range(1,901):
            nes.frame(0 if tick<=start else (128,128,0,0,64,64,0,0)[(tick-start-1)%8])
        traces.append(dict(mash_start=start,updates=900,calls=count,refill_requests=events))
        print(traces[-1],flush=True)

actual=subprocess.check_output([str(exe)],input='\n'.join(' '.join(map(str,r)) for r in cases),text=True)
actual=[tuple(map(int,row.split())) for row in actual.splitlines()]
assert len(actual)==len(expected)
errors=[dict(case=label,input=row,expected=e,actual=a) for label,row,e,a in zip(labels,cases,expected,actual) if e!=a]
assert source==digest()
report=dict(passed=not errors,cases=len(cases),boundary_cases=unit_count,traces=traces,errors=errors[:20],source_sha256=source,rom_sha256=hashlib.sha256(rom).hexdigest(),scope=__doc__.strip())
(O/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2));assert not errors
