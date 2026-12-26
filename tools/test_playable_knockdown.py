"""Behavioral regressions for guard counters, reaction duration and Hippo rounds."""
from pathlib import Path
import subprocess
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/knockdown-tests';O.mkdir(exist_ok=True)
if not (O/"avr").exists():write_stubs(O)
(O/'test.c').write_text(r'''#include <assert.h>
#include <stdio.h>
#include "PunchOutCore.h"
static PunchOutCore c;
int main(void){
 PunchOutRenderState frame;
 for(int round=2;round<=3;++round){
  PO_Init(&c);for(int a=0x321;a<=0x324;++a)c.ram[a]=0;
  PO_RoundFlow_StartRound(&c.round_flow,c.ram,PO_RAM_SIZE,round);
  assert(c.ram[0x323]==2 && c.ram[0x324]==0);
 }
 PO_Init(&c);PO_SetInput(&c,PO_INPUT_B);PO_Frame(&c,&frame);
 assert(c.mac_action==PO_MAC_LEFT_BODY);
 PO_RoundFlow_StartOpponentKnockdown(&c.round_flow,c.ram,PO_RAM_SIZE);
 PO_Frame(&c,&frame);assert(c.mac_action==PO_MAC_NEUTRAL && c.mac_action_timer==0);

 for(int kd=1;kd<=3;++kd){PO_Init(&c);c.ram[0x3d1]=kd;PO_RoundFlow_StartOpponentKnockdown(&c.round_flow,c.ram,PO_RAM_SIZE);assert(c.ram[5]==1 && c.ram[0x3d1]==kd);}
 PO_Init(&c);PO_RoundFlow_StartMacKnockdown(&c.round_flow,c.ram,PO_RAM_SIZE);
 assert(c.round_flow.count==0 && c.round_flow.hold_frames==0);
 for(int i=1;i<=548;++i){PO_RoundFlow_Frame(&c.round_flow,c.ram,PO_RAM_SIZE,0,0);
  assert(c.round_flow.count==(i<233?0:1+(i-233)/35));
  if(i<548)assert(c.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT);
 }
 assert(c.round_flow.winner==PO_ROUND_FLOW_WIN_OPPONENT);
 PO_Init(&c);PO_RoundFlow_StartMacKnockdown(&c.round_flow,c.ram,PO_RAM_SIZE);
 int rising=0,stood=0;
 for(int i=1;i<600;++i){PO_RoundFlow_Frame(&c.round_flow,c.ram,PO_RAM_SIZE,128,(i&1)?128:0);
  if(!rising && c.round_flow.hold_frames==160)rising=i;
  if(c.round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT){stood=i;break;}
  assert(c.ram[0x300]==0);
 }
 assert(rising && stood-rising==32 && c.ram[0x300]==1);
 printf("PASS: first count 233, count cadence 35, KO 548, combat locked during 32-frame rise (%d..%d)\n",rising,stood);
}
''')
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
subprocess.run([str(O/'test.exe')],check=True)

