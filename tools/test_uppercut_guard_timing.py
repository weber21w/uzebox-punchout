"""The uppercut posts its guard cue late in windup, not on Start."""
from pathlib import Path
import subprocess,json
from screen_capture import prg,CPU
R=Path(__file__).resolve().parents[1];O=R/'build/uppercut-guard';O.mkdir(parents=True,exist_ok=True)
m=bytearray(65536);m[0x8000:0xa000]=prg[11*8192:12*8192];m[0xa000:]=prg[13*8192:]
m[0x50]=0x8d;m[0xbc]=1
cue=None
for tick in range(77):
 c=CPU(m);c.pc=0x8319;c.depth=1;c.push(0x6f);c.push(0xff)
 for _ in range(20000):
  if c.pc==0x7000:break
  c.step()
 if m[0x99]:cue=tick;break
assert cue==34,(cue,m[0x50])
h=r'''#include <assert.h>
#include "PunchOutCore.c"
int main(){
 PunchOutCore c;PO_Init(&c);PO_StartMatch(&c,1);
 c.round_flow.phase=PO_ROUND_FLOW_PHASE_FIGHT;
 c.opponent_phase=PO_OPP_PHASE_IDLE;
 c.ram[0x50]=1;c.ram[0x51]=0;c.ram[0x342]=2;
 c.ram[0x90]=1;c.ram[0x97]=0;c.ram[0x4a]=0;c.ram[0x4fd]=0;
 c.mac_vm.last_input_pressed=PO_INPUT_START;
 c.input_now=c.input_pressed=PO_INPUT_START;MacFrame(&c);
 assert(c.mac_action==PO_MAC_STAR_PUNCH && c.mac_action_timer==77);
 assert(c.ram[0x90]==1);
 c.input_now=c.input_pressed=0;
 for(int t=1;t<=35;t++){
  MacFrame(&c);
  assert(c.ram[0x90]==(t==35?0x83:1));
 }
 return 0;
}'''
(O/'test.c').write_text(h)
sources=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_ATLAS_RENDERER=1','-DPO_DIAGNOSTICS=0','-I'+str(R/'default/playable/host-test'),'-I'+str(R/'src'),*map(str,sources),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
subprocess.run([str(O/'test.exe')],check=True)
report=dict(passed=True,native_cue_offset=cue,guard_consumption_offset=35,immediate_reaction=False)
(O/'validation.json').write_text(json.dumps(report,indent=2));print(report)
