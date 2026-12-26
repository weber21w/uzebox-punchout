"""Compare playable D-pad polling with ROM $B001 and exercise action dispatch."""
from pathlib import Path
import subprocess,json
from mini6502 import CPU
from extract_opponent_headers import read_prg
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/direction-tests';O.mkdir(exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
(O/'test.c').write_text(r'''
#include <assert.h>
#include <stdio.h>
#include <fcntl.h>
#include <io.h>
#include "PunchOutCore.h"
static PunchOutCore c;
static void tick(unsigned b){
 PO_MacActionVM_PollDirection(c.ram,PO_RAM_SIZE,b);
 PO_MacActionVM_FrameInput(&c.mac_vm,c.ram,PO_RAM_SIZE,b,0,&c.reward_vm,1);
}
static void behavior(void){
 for(unsigned lag=0;lag<=9;++lag){po_lag_comp=lag;
  PO_Init(&c);tick(0x26);tick(0);assert(c.mac_vm.action==PO_MACACTION_NEUTRAL);
  tick(0);tick(2);assert(c.mac_vm.action==PO_MACACTION_NEUTRAL);
  tick(2);assert(c.mac_vm.action==PO_MACACTION_DODGE_LEFT && c.mac_vm.timer==34);
  for(unsigned i=0;i<40;++i)tick(2);
  assert(c.mac_vm.action==PO_MACACTION_NEUTRAL); /* holding never repeats */
  tick(1);tick(1);assert(c.mac_vm.action==PO_MACACTION_NEUTRAL);
  tick(0);tick(1);tick(1);assert(c.mac_vm.action==PO_MACACTION_NEUTRAL); /* one released poll insufficient */
  tick(0);tick(0);tick(1);tick(1);assert(c.mac_vm.action==PO_MACACTION_DODGE_RIGHT);
  PO_Init(&c);tick(3);tick(3);assert(c.mac_vm.action==PO_MACACTION_DODGE_RIGHT);
  PO_Init(&c);tick(4);tick(4);assert(c.mac_vm.action==PO_MACACTION_BLOCK);
  tick(0);tick(0);tick(0);tick(0);tick(4);tick(4);assert(c.mac_vm.action==PO_MACACTION_DUCK);
  PO_Init(&c);for(unsigned i=0;i<60;++i)tick(4);
  assert(c.mac_vm.action==PO_MACACTION_BLOCK);tick(0);assert(c.mac_vm.action==PO_MACACTION_BLOCK);
  tick(0);assert(c.mac_vm.action==PO_MACACTION_NEUTRAL);
  PO_Init(&c);PO_MacActionVM_ForceAction(&c.mac_vm,PO_MACACTION_HITSTUN,3);
  c.ram[0x50]=16;c.ram[0x51]=0; /* Unpaired, caller-supplied VM timer. */
  tick(2);tick(2);assert(c.mac_vm.action==PO_MACACTION_HITSTUN);
  tick(2);assert(c.mac_vm.action==PO_MACACTION_DODGE_LEFT); /* pending until actionable */
 }
}
int main(int argc,char **argv){
 if(argc>1){behavior();puts("PASS: qualification, release/rearm, hold, direction priority, block/duck, queued recovery, lag 0..9");return 0;}
 _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
 int old,h,b;while((old=getchar())!=EOF){h=getchar();b=getchar();assert(b!=EOF);c.ram[0xD2]=old;c.ram[0xD3]=h;PO_MacActionVM_PollDirection(c.ram,PO_RAM_SIZE,b);putchar(c.ram[0xD2]);putchar(c.ram[0xD3]);}return 0;
}
''')
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
exe=O/'test.exe'
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(exe)],check=True)
subprocess.run([str(exe),'behavior'],check=True)
prg=read_prg(R/'assets/punchout.nes');m=bytearray(65536);m[0xa000:]=prg[13*8192:]
inputs=bytearray();expected=bytearray()
for old in range(16):
 for history in range(256):
  for direction in range(16):
   m[0xd2]=old;m[0xd3]=history;cpu=CPU(m);cpu.a=direction;cpu.x=0;cpu.call(0xb001)
   inputs+=bytes((old,history,direction));expected+=bytes(m[0xd2:0xd4])
actual=subprocess.check_output([str(exe)],input=inputs)
assert actual==expected,next((i//2 for i,(a,b) in enumerate(zip(actual,expected)) if a!=b),'length')
report=dict(passed=True,rom_poll_cases=len(inputs)//3,behavior='Held, released, changed, queued, block/duck, priority; lag 0..9')
(O/'validation.json').write_text(json.dumps(report,indent=2));print(report)
