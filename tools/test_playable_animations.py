"""Exercise original enemy hit-state requests independently of guard openings."""
from pathlib import Path
import subprocess
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/animation-tests';O.mkdir(exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
(O/'test.c').write_text(r'''
#include <assert.h>
#include <stdio.h>
#include "PunchOutCore.h"
static PunchOutCore c;static PunchOutRenderState f;
int main(void){setbuf(stdout,NULL);
 unsigned buttons[]={PO_INPUT_B,PO_INPUT_A,PO_INPUT_B|PO_INPUT_UP,PO_INPUT_A|PO_INPUT_UP};
 unsigned states[]={16,15,14,13};
 for(int match=0;match<14;++match)for(int punch=0;punch<4;++punch){
  PO_Init(&c);PO_StartMatch(&c,match);c.ram[0x97]=1;int seen=0;
  for(int i=0;i<45;++i){
   for(int j=0;j<4;++j)c.ram[0xb6+j]=0;
   PO_SetInput(&c,i==0?buttons[punch]:0);PO_Frame(&c,&f);
   if(f.fight_graphics_valid && f.fight_graphics_source_frame==states[punch]+(match==4?4:0))seen=1;
  }
  printf("match=%d punch=%d reaction=%d seen=%d health=%d\n",match,punch,states[punch],seen,c.opponent_stamina);
  assert(seen);
  assert(match==4 && punch>=2 ? c.opponent_stamina==96 : c.opponent_stamina<96);
 }
 PO_Init(&c);PO_StartMatch(&c,0);PO_GameplayRam_SetOpponentHealth(c.ram,PO_RAM_SIZE,1);c.ram[0x97]=1;
 int down=0,animated=0;
 for(int i=0;i<1500;++i){
  PO_SetInput(&c,i==0?PO_INPUT_B:0);PO_Frame(&c,&f);
  if(c.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT){down=1;if(f.fight_graphics_source_frame==2)animated=1;assert(c.mac_stamina==96);}
  if(down && c.round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT){printf("opponent got up at %d anchor=%d,%d\n",i,c.ram[0xb0],c.ram[0xb1]);break;}
 }
 assert(down && animated);
 puts("PASS: 56 hand/height-specific reaction streams and animated opponent count");
 return 0;
}''')
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
subprocess.run([str(O/'test.exe')],check=True)

