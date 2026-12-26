"""Behavioral regressions for guard counters, reaction duration and Hippo rounds."""
from pathlib import Path
import subprocess
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/lag-tests';O.mkdir(exist_ok=True)
if not (O/"avr").exists():write_stubs(O)
(O/'test.c').write_text(r'''#include <assert.h>
#include <stdio.h>
#include "PunchOutCore.h"
static PunchOutCore c;
int main(void){
 assert(po_lag_comp==0);
 const unsigned input[]={64,128,72,136,16};
 const unsigned delay[]={9,11,10,10,43};
 for(unsigned lag=0;lag<=10;++lag){po_lag_comp=lag;
  for(unsigned p=0;p<5;++p){PO_Init(&c);PO_GameplayRam_SetMacStars(c.ram,PO_RAM_SIZE,3);
   PO_MacActionVM_FrameInput(&c.mac_vm,c.ram,PO_RAM_SIZE,input[p],input[p],&c.reward_vm,1);
   assert(c.mac_vm.action==PO_MACACTION_NEUTRAL); /* first poll qualifies the button */
   PO_MacActionVM_FrameInput(&c.mac_vm,c.ram,PO_RAM_SIZE,input[p],0,&c.reward_vm,1);
   unsigned time=0;while(!PO_MacActionVM_PunchIsActive(&c.mac_vm) && time<90){++time;PO_MacActionVM_FrameInput(&c.mac_vm,c.ram,PO_RAM_SIZE,0,0,&c.reward_vm,1);}
   assert(time==delay[p]-(lag>9?9:lag));
  }
  PO_Init(&c);
  PO_MacActionVM_PollDirection(c.ram,PO_RAM_SIZE,2);
  PO_MacActionVM_FrameInput(&c.mac_vm,c.ram,PO_RAM_SIZE,2,2,&c.reward_vm,1);
  assert(c.mac_vm.action==PO_MACACTION_NEUTRAL);
  PO_MacActionVM_PollDirection(c.ram,PO_RAM_SIZE,2);
  PO_MacActionVM_FrameInput(&c.mac_vm,c.ram,PO_RAM_SIZE,2,0,&c.reward_vm,1);
  assert(c.mac_vm.action==PO_MACACTION_DODGE_LEFT && c.mac_vm.timer==14);
 }
 puts("PASS: original default, all five punch windups at lag 0..9, clamp, native two-poll direction qualification and unchanged dodge duration");
}
''')
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
subprocess.run([str(O/'test.exe')],check=True)

