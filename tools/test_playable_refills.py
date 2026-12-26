from pathlib import Path
from avr_tools import host_compiler
import sys,subprocess,json
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'tools'))
from screen_capture import Memory,CPU
from extract_opponent_headers import MATCHES
T=R/'default/playable/recovery-test';T.mkdir(exist_ok=True)
(T/'refill-test.c').write_text(r'''
#include <stdio.h>
#include <string.h>
#include "PunchOutRefereeVM.h"
#include "PunchOutGameplayRam.h"
int main(void){unsigned mode,match,kd,round,hp,status,rng,minute,count;u8 ram[2048];PO_RefereeVM v;
while(scanf("%u%u%u%u%u%u%u%u%u",&mode,&match,&kd,&round,&hp,&status,&rng,&minute,&count)==9){
memset(ram,0,sizeof ram);ram[1]=match;ram[2]=(u8[]){0,2,5,0,1,2,3,5,4,3,0,3,4,5}[match];ram[6]=round;
ram[0x3D0]=ram[0x3D1]=kd;ram[0x3CA]=0;ram[0x391]=hp;ram[0x50]=status;ram[0x18]=rng;ram[0x302]=minute;ram[0x3B1]=255;
if(mode){PO_RefereeVM_StartMacKnockdown(&v,ram,2048,round);v.getup_meter=1;v.decision_score_hi=count;v.getup_gesture_timer=1;ram[0xD5]=128;PO_RefereeVM_FrameMacCount(&v,ram,2048,count,0);printf("%u %u\n",ram[0x397],PO_GameplayRam_GetMacHearts(ram,2048));}
else {PO_RefereeVM_StartOpponentKnockdown(&v,ram,2048);printf("%u %u\n",v.getup_health,v.count_target);}
}return 0;}
''')
exe=T/'refill-test.exe'
subprocess.run([host_compiler(),'-std=c99','-O2','-I'+str(R/'default/playable/host-test'),'-I'+str(R/'src'),str(T/'refill-test.c'),str(R/'src/PunchOutRefereeVM.c'),str(R/'src/PunchOutGameplayRam.c'),'-o',str(exe)],check=True)
cases=[];expected=[]
for match in range(14):
 m=Memory();m[1]=match;c=CPU(m);c.call(0xaae5)
 profile=bytes(m[0x5a0:0x600]);ptr=m[0x5d0]|m[0x5d1]<<8
 for kd in range(1,7):
  for count in range(4,10):
   # Execute just the original refill operation; its row/count index is
   # supplied by $B48C-$B492. Hearts decode follows $B4A2-$B4B2.
   m[0xe6]=ptr&255;m[0xe7]=ptr>>8;c.y=(kd-1)*12+2+count;c.x=0;c.call(0xb439)
   value=m[ptr+(kd-1)*12+2+count]
   cases.append((1,match,kd,1,0,0,0,3,count));expected.append((m[0x397],max(1,((value>>4)&3)*3)))
  for rnd,elapsed,remain in ((1,0,3),(1,1,1),(2,0,3)):
   for hp in (0,16,32,48,64,80,96):
    for status in (0,13):
     for rng in (0,3,6,63,128,255):
      m[5]=1;m[6]=rnd;m[0x3ca]=0;m[0x3d1]=kd-1;m[0x3c9]=(kd-1)*8
      m[0xba]=255 if match==4 else 0;m[0x391]=hp;m[0x50]=status;m[0x18]=rng;m[0x302]=elapsed;m[0x39e]=0
      c.call(0xb2eb)
      health=m[0x39e];target=m[0xc4]-0x99 if health else 10
      cases.append((0,match,kd,rnd,hp,status,rng,remain,0));expected.append((health,target))
out=subprocess.check_output([str(exe)],input='\n'.join(' '.join(map(str,row)) for row in cases),text=True)
actual=[tuple(map(int,line.split())) for line in out.splitlines()]
assert len(actual)==len(expected)
errors=[(case,a,e) for case,a,e in zip(cases,actual,expected) if a!=e]
assert not errors,errors[:8]
report=dict(passed=True,rom_refill_comparisons=len(cases),opponents=14)
(T/'refill-validation.json').write_text(json.dumps(report,indent=2));print(report)
