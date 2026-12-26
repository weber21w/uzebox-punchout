"""Combo opener recovery must accept real follow-up input during stun."""
from pathlib import Path
import subprocess,json
R=Path(__file__).resolve().parents[1];O=R/'build/combo-openers';O.mkdir(parents=True,exist_ok=True)
h=r'''#include <assert.h>
#include <stdio.h>
#include "PunchOutCore.c"
static PunchOutCore c;static PunchOutRenderState f;
static void tick(unsigned b){PO_SetInput(&c,b);PO_Frame(&c,&f);}
static void opener(int m,int a){
 PO_Init(&c);PO_StartMatch(&c,m);for(int i=0;i<4;i++)tick(0);
 c.ram[0x4a]=24;c.ram[0x4b]=0;StartMacAction(&c,a,12);
 for(int i=0;i<4;i++)c.ram[0xb6+i]=0;
 ApplyMacPunchHit(&c,a>=PO_MAC_LEFT_HEAD?PO_REWARD_HIT_HEAD:PO_REWARD_HIT_BODY,0);
}
int main(){
 for(int m=0;m<14;m++)if(m!=4)for(int a=5;a<=8;a++){
  opener(m,a);int duration=a==5?10:a==6?9:14;
  assert(c.mac_action_timer==duration && c.ram[0x51]==0x80);
  for(int i=0;i<duration;i++)tick(0);
  assert(c.mac_action==PO_MAC_NEUTRAL && c.ram[0x50]==0x81);
  tick(0);tick(PO_INPUT_A|PO_INPUT_UP);tick(PO_INPUT_A|PO_INPUT_UP);
  assert(c.mac_action==PO_MAC_RIGHT_HEAD);
 }
 /* Only the opener is injected: subsequent contacts must come from input. */
 for(int m=0;m<4;m++){
  opener(m,PO_MAC_LEFT_HEAD);
  for(int punch=0;punch<3;punch++){
   int wait=0;while((c.mac_action!=PO_MAC_NEUTRAL || c.ram[0x50]==0x81) && wait++<40)tick(0);
   assert(wait<40 && c.ram[0x4a]);
   unsigned hp=c.opponent_stamina,b=(punch&1?PO_INPUT_B:PO_INPUT_A)|PO_INPUT_UP;
   for(int i=0;i<18 && c.opponent_stamina==hp;i++)tick(b);
   assert(c.opponent_stamina<hp);tick(0);
  }
 }
 puts("PASS 52 opener returns and 12 input-driven follow-up hits");
}'''
(O/'test.c').write_text(h)
sources=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_ATLAS_RENDERER=1','-DPO_DIAGNOSTICS=0','-I'+str(R/'default/playable/host-test'),'-I'+str(R/'src'),*map(str,sources),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
subprocess.run([str(O/'test.exe')],check=True)
from screen_capture import prg,CPU
rom_checks=0
for state in (10,9,12,11):
 for opening in (0,24):
  m=bytearray(65536);m[0x8000:0xa000]=prg[11*8192:12*8192];m[0xa000:]=prg[13*8192:];m[0x50]=state|128;m[0xbc]=1;m[0x4a]=opening;m[0x4b]=0;contact=None
  for tick in range(100):
   c=CPU(m);c.pc=0x8319;c.depth=1;c.push(0x6f);c.push(0xff)
   for _ in range(20000):
    if c.pc==0x7000:break
    c.step()
   if m[0x58]&128 and contact is None:contact=tick;m[0x58]=3
   if contact is not None and (m[0x50]==129 or m[0x51]==131):
    expected=({10:10,9:9,12:14,11:14} if opening else {10:17,9:19,12:21,11:21})[state]
    assert tick-contact==expected and (m[0x50]==129)==bool(opening)
    rom_checks+=1;break
  else:raise AssertionError('native punch did not recover')
assert rom_checks==8


(O/'validation.json').write_text(json.dumps(dict(passed=True,rom_recovery_checks=rom_checks,opener_returns=52,input_driven_followup_hits=12),indent=2))
