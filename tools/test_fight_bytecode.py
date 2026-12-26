"""Compare SPI bytecode's state transitions with the retained native C gates."""
from pathlib import Path
import subprocess,json
from test_live_fight_graphics_bridge import write_stubs
from avr_tools import host_compiler
R=Path(__file__).resolve().parents[1];O=R/'default/playable/bytecode-tests';O.mkdir(exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
flags=[host_compiler(),'-std=c99','-O2','-I'+str(O),'-I'+str(R/'src')]
rename=['-D'+name+'=reference_'+name for name in ('PO_FramePathVM_Clear','PO_FramePathVM_Reset','PO_FramePathVM_ArmContact','PO_FramePathVM_FrameC291','PO_FramePathVM_FrameC4E7','PO_FramePathVM_StartNeutral','PO_FramePathVM_Frame')]
subprocess.run([*flags,*rename,'-c',str(R/'src/PunchOutFramePathVM.c'),'-o',str(O/'reference.o')],check=True)
(O/'test.c').write_text(r'''
#include <stdio.h>
#include <string.h>
#include "PunchOutFramePathVM.h"
u8 reference_PO_FramePathVM_FrameC291(PO_FramePathVM*,u8*,u16);
u8 reference_PO_FramePathVM_FrameC4E7(PO_FramePathVM*,u8*,u16);
static unsigned long seed=749;
static u8 rnd(void){seed=seed*1664525UL+1013904223UL;return seed>>24;}
int main(void){
 u8 a[0x800],b[0x800];PO_FramePathVM x,y;
 unsigned long n;unsigned k;int entry;
 for(n=0;n<200000;n++){
  for(k=0;k<sizeof(a);k++)a[k]=rnd();
  /* Exercise all neutral/request gates and short timer boundaries heavily. */
  if(n&1)a[0x90]=(u8[]){0,1,0x81,2,0x80}[rnd()%5];
  if(n&2){a[0x92]=rnd()%3;a[0x4A]=rnd()%4;a[0x4FD]=(u8[]){0,1,0x80,0x81}[rnd()%4];a[0x4FE]=rnd()%3;a[0xAC]=(u8[]){0,1,0x80}[rnd()%3];a[0x50]=1;}
  for(entry=0;entry<2;entry++){
   memcpy(b,a,sizeof(a));memset(&x,0x35,sizeof(x));x.enabled=n%19!=0;y=x;
   u8 r=entry?reference_PO_FramePathVM_FrameC4E7(&x,a,sizeof(a)):reference_PO_FramePathVM_FrameC291(&x,a,sizeof(a));
   u8 s=entry?PO_FramePathVM_FrameC4E7(&y,b,sizeof(b)):PO_FramePathVM_FrameC291(&y,b,sizeof(b));
   if(r!=s || memcmp(a,b,sizeof(a)) || memcmp(&x,&y,sizeof(x))){printf("FAIL %lu %d %u %u\n",n,entry,r,s);return 1;}
  }
 }
 puts("PASS: 400000 bytecode/native transitions, full RAM and VM state identical");return 0;
}
''')
subprocess.run([*flags,'-DPO_SPI_FIGHT_VM=1',str(O/'test.c'),str(O/'reference.o'),str(R/'src/PunchOutFramePathVM.c'),str(R/'src/PunchOutFightBytecode.c'),'-o',str(O/'test.exe')],check=True)
subprocess.run([str(O/'test.exe')],check=True)
(O/'validation.json').write_text(json.dumps(dict(passed=True,transitions=400000,full_ram_and_vm_state=True),indent=2))
