from pathlib import Path
import subprocess,json
R=Path(__file__).resolve().parents[1];T=R/'default/playable/recovery-test';T.mkdir(exist_ok=True)
h=r'''
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include "PunchOutCore.h"
static PunchOutCore c;static PunchOutRenderState f;
int main(void){for(unsigned m=2;m<=7;m+=5)for(unsigned owner=1;owner<=2;++owner){
 PO_Init(&c);PO_StartMatch(&c,m);PO_SetInput(&c,0);
 for(unsigned n=0;n<15;++n)PO_Frame(&c,&f);
 /* Interrupt a locked pattern with a pending long delay. Its replacement
  * must clear that VM state, not only change the current displayed pose. */
 c.bank0_action_vm.last_selected=3;c.bank0_pattern_vm.offset=41;c.bank0_pattern_vm.delay_39=200;
 PO_RamWrite8(&c,0x36,128);PO_RamWrite8(&c,0x37,0);PO_RamWrite8(&c,0x39,200);PO_RamWrite8(&c,0xBA,5);
 c.round_flow.phase=owner;c.round_flow.lock_normal_logic=1;
 if(owner==1){c.round_flow.hold_frames=255;PO_RamWrite8(&c,0x91,0x83);PO_RamWrite8(&c,0x39e,80);}
 else {c.round_flow.hold_frames=129;PO_RamWrite8(&c,0x397,64);}
 PO_Frame(&c,&f);
 printf("%u %u %u %u %u\n",m,owner,c.round_flow.phase,c.bank0_action_vm.last_selected,c.bank0_pattern_vm.delay_39);
 assert(c.round_flow.phase==0);assert(c.bank0_action_vm.last_selected==(owner==1?0:7));
 assert(c.bank0_pattern_vm.offset!=41 && c.bank0_pattern_vm.delay_39!=200);assert(PO_RamRead8(&c,0xBA)==0);
 }return 0;}
'''
(T/'honda-reset.c').write_text(h)
sources=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
exe=T/'honda-reset.exe'
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_ATLAS_RENDERER=1','-DPO_DIAGNOSTICS=0','-I'+str(R/'default/playable/host-test'),'-I'+str(R/'src'),*map(str,sources),str(T/'honda-reset.c'),'-o',str(exe)],check=True)
print(subprocess.check_output([str(exe)],text=True))
(T/'honda-reset-validation.json').write_text(json.dumps(dict(passed=True,matches=[2,7],mac_getup=True,opponent_getup=True,pattern_and_delay_reset=True),indent=2))
