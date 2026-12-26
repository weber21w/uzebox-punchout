"""Countdown adapter versus ROM $8759 for every match/round clock rate."""
from pathlib import Path
import subprocess,json
from screen_capture import Memory,CPU
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/clock-reference';O.mkdir(exist_ok=True)
if not (O/"avr").exists():write_stubs(O)
(O/'test.c').write_text(r'''#include <stdio.h>
#include <io.h>
#include <fcntl.h>
#include "PunchOutGameplayRam.h"
int main(void){_setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);unsigned char r[2048],out[5];while(fread(r,1,2048,stdin)==2048){out[4]=PO_GameplayRam_TickClock(r,2048);out[0]=r[0x302];out[1]=r[0x304]*10+r[0x305];out[2]=r[0x306];out[3]=r[0x307];fwrite(out,1,5,stdout);}return 0;}
''')
exe=O/'test.exe';subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-I'+str(O),'-I'+str(R/'src'),str(R/'src/PunchOutGameplayRam.c'),str(O/'test.c'),'-o',str(exe)],check=True)
inputs=bytearray();expected=bytearray();labels=[];rates=[]
for match in range(14):
 for round in range(1,4):
  m=Memory();m[0x10]=16;m[1]=match;c=CPU(m);c.call(0xaae5);m[6]=round;c.call(0xab58,maxsteps=500000)
  rate=(m[0x5d8+round*2]<<8)|m[0x5d9+round*2];rates.append([match,round,rate]);m[0xa000]=7
  for elapsed in (0,9,59,60,178,179):
   for fraction in (0,255,25000,25600):
    for mode in (0,1,2):
     m[0x300]=mode!=2;m[0x301]=mode==1;m[0x302]=elapsed//60;m[0x304]=(elapsed%60)//10;m[0x305]=elapsed%10
     m[0x306]=fraction>>8;m[0x307]=fraction&255;m[0x308]=rate>>8;m[0x309]=rate&255;m[0x30a]=0
     inp=bytearray(m[:2048]);left=180-elapsed;inp[0x302]=left//60;inp[0x304]=(left%60)//10;inp[0x305]=left%10;inp[6]=round
     inputs+=inp;c.call(0x8759)
     left=180-(m[0x302]*60+m[0x304]*10+m[0x305])
     expected+=bytes((left//60,left%60,m[0x306],m[0x307],int(left==0)));labels.append((match,round,elapsed,fraction,mode))
actual=subprocess.check_output([str(exe)],input=inputs)
assert len(actual)==len(expected)
for i,label in enumerate(labels):assert actual[i*5:i*5+5]==expected[i*5:i*5+5],(label,list(actual[i*5:i*5+5]),list(expected[i*5:i*5+5]))
report={'passed':True,'cases':len(labels),'rates':rates,'scope':'Original-ROM clock cadence, fractional carry, minute rollover, script pause, disabled clock and round expiry; countdown representation converted.'}
(O/'validation.json').write_text(json.dumps(report,indent=2));print('PASS',len(labels),'ROM clock cases; 14 opponents, 3 rounds')
