"""Player-facing hit, block, exhaustion and dodge regressions in the live core."""
from pathlib import Path
import subprocess
import re
from extract_opponent_headers import MATCHES,read_prg,le16
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/player-tests';O.mkdir(exist_ok=True)
prg=read_prg(R/'assets/punchout.nes')
rows=re.search(r'star_profile\[14\]\[3\].*?=\{(.*?)\};',(R/'src/PunchOutCore.c').read_text(),re.S)[1]
actual=[tuple(map(int,row.split(','))) for row in re.findall(r'\{([^{}]+)\}',rows)]
expected=[]
for name,bank,record in MATCHES[:14]:
 ptr=le16(prg,bank*8192+record+14);at=bank*8192+ptr-0x8000
 expected.append(tuple(prg[at+n] for n in (16,17,20)))
assert actual==expected,(actual,expected)
if not (O/'avr').exists():write_stubs(O)
(O/'test.c').write_text(r'''#include <assert.h>
#include <stdio.h>
#include "PunchOutCore.h"
#include "PunchOutGameplayRam.h"
#include "PunchOutFightContactVM.h"
#include "PunchOutOpponents.h"
static PunchOutCore c,probe;static PunchOutRenderState f;
static void tick(unsigned b){PO_SetInput(&c,b);PO_Frame(&c,&f);}
int main(void){setbuf(stdout,NULL);
 const unsigned buttons[]={PO_INPUT_B,PO_INPUT_A,PO_INPUT_B|PO_INPUT_UP,PO_INPUT_A|PO_INPUT_UP};
 const unsigned damage[]={4,5,5,5};
 for(int p=0;p<4;++p){
  PO_Init(&c);PO_StartMatch(&c,0);c.ram[0x97]=1;tick(buttons[p]);for(int i=0;i<20;++i)tick(0);
  assert(c.opponent_stamina==96-damage[p]);assert(c.mac_hearts==20);
  for(int i=0;i<500 && c.opponent_phase==PO_OPP_PHASE_STUN;++i)tick(0);
  assert(c.opponent_phase!=PO_OPP_PHASE_STUN);
  PO_StartMatch(&c,4);for(int i=0;i<4;++i)tick(0);tick(buttons[p]);for(int i=0;i<20;++i)tick(0);
  assert(c.opponent_stamina==96);assert(c.mac_hearts==19);
 }
 /* Random script branches receive a fresh byte every frame, without hits. */
 PO_StartMatch(&c,0);unsigned previous=0,changes=0;
 for(int i=0;i<120;++i){tick(0);assert(c.ram[0x18]==c.rng);changes+=c.ram[0x18]!=previous;previous=c.ram[0x18];}
 assert(changes>100);
 /* Both lateral dodges use $76/$77=FF in the original Mac streams.
    Predict only to time the input; real damage/recovery runs via PO_Frame. */
 for(int m=1;m<2;++m)for(int direction=0;direction<2;++direction){
  PO_StartMatch(&c,m);PO_GameplayRam_SetMacHearts(c.ram,PO_RAM_SIZE,0);c.ram[0x328]=32;c.mac_hearts=0;
  int dodges=0;
  for(int i=0;i<5000 && c.mac_hearts==0;++i){
   probe=c;PO_SetInput(&probe,0);PO_Frame(&probe,&f);
   unsigned input=0;
   if(probe.fight_contact_vm.last_event==PO_FIGHTCONTACT_EVENT_OPPONENT_HIT_MAC && c.mac_vm.timer==0)
    input=direction?PO_INPUT_LEFT:PO_INPUT_RIGHT;
   tick(input);
   if(c.fight_contact_vm.last_event==PO_FIGHTCONTACT_EVENT_OPPONENT_WHIFF){
    ++dodges;assert(c.ram[0x98]==4 && c.ram[0xBD]==4);
    assert(c.ram[0xB4]==0 && c.ram[0xB5]==0);
   }
  }
  printf("recovery check %d %d hearts=%u meter=%u adjustment=%u dodges=%d state=%u phase=%u\n",m,direction,c.mac_hearts,c.ram[0x328],c.ram[0x5a0],dodges,c.ram[0x90],c.round_flow.phase);
  assert(c.mac_hearts==25);assert(dodges>=1 && dodges<=2);assert(c.mac_stamina==96);
  printf("match %d direction %d recovered after %d dodges\n",m,direction,dodges);


 }
 for(int m=0;m<14;++m) {
  PO_StartMatch(&c,m);PO_GameplayRam_SetMacHearts(c.ram,PO_RAM_SIZE,0);c.ram[0x328]=32;
  int count=0;while(!PO_GameplayRam_GetMacHearts(c.ram,PO_RAM_SIZE) && count++<3)
   PO_RewardVM_OnDodge(&c.reward_vm,c.ram,PO_RAM_SIZE);
  assert(count<=2);assert(PO_GameplayRam_GetMacHearts(c.ram,PO_RAM_SIZE)==25);
 }
 /* Probe natural strikes across profiles; at least one script must take
    a distinct dodge continuation instead of the old ordinary-miss branch. */
 int changed=0;
 for(int m=0;m<14;++m){
  PO_StartMatch(&c,m);
  for(int i=0;i<1500;++i){
   probe=c;PO_SetInput(&probe,0);PO_Frame(&probe,&f);
   unsigned input=probe.fight_contact_vm.last_event==PO_FIGHTCONTACT_EVENT_OPPONENT_HIT_MAC && !c.mac_vm.timer ? PO_INPUT_LEFT:0;
   tick(input);
   if(c.fight_contact_vm.last_event!=PO_FIGHTCONTACT_EVENT_OPPONENT_WHIFF)continue;
   probe=c;probe.ram[0x98]=probe.ram[0xBD]=2;int diverged=0;
   for(int j=0;j<90;++j){
    tick(0);PO_SetInput(&probe,0);PO_Frame(&probe,&f);
    if(c.ram[0x93]!=probe.ram[0x93] || c.ram[0x94]!=probe.ram[0x94] || c.ram[0xA1]!=probe.ram[0xA1])diverged=1;
   }
   changed+=diverged;printf("dodge continuation match=%d different=%d\n",m,diverged);break;
  }
 }
 assert(changed>0);
 /* Isolate the star counter with unguarded punches and full script recovery. */
 PO_StartMatch(&c,0);
 for(int punch=0;punch<20;++punch){
  c.ram[0x97]=1;tick(PO_INPUT_B);for(int i=0;i<20;++i)tick(0);
  for(int i=0;i<500 && c.opponent_phase==PO_OPP_PHASE_STUN;++i)tick(0);
  assert(c.mac_stars==(punch==19?1:0));
 }
 assert(c.opponent_stamina==16);
 tick(PO_INPUT_START);assert(c.mac_stars==0);
 for(int i=0;i<32;++i)tick(0);
 /* Find real guard windows without changing script defenses. */
 int blocks=0;
 for(int m=0;m<14;++m){
  PO_StartMatch(&c,m);
  for(int i=0;i<500;++i){
   tick(i%32==0 ? PO_INPUT_A|PO_INPUT_UP : 0);
   if((c.ram[0x90]&127)==5 && c.opponent_phase==PO_OPP_PHASE_STUN){
    ++blocks;printf("live block match=%d frame=%d hearts=%d health=%d\n",m,i,c.mac_hearts,c.opponent_stamina);break;
   }
  }
 }
 assert(blocks>0);
 /* Four guard reactions for every opponent, with controlled guard input. */
 for(int m=0;m<14;++m)for(int punch=0;punch<4;++punch){
  PO_StartMatch(&c,m);int seen=0;
  for(int i=0;i<24;++i){
   for(int j=0;j<4;++j)c.ram[0xB6+j]=8;
   tick(i==0?buttons[punch]:0);
   if(f.fight_graphics_valid && f.fight_graphics_source_frame==8-punch)seen=1;
  }
  assert(seen && c.opponent_stamina==96 && c.mac_hearts==19 && c.mac_stars==0);
 }
 /* Counter reset, saturation, loss on hit, and star punches cannot farm stars. */
 PO_StartMatch(&c,2);
 for(int i=0;i<6;++i)PO_RewardVM_ApplyMacHitCustom(&c.reward_vm,c.ram,PO_RAM_SIZE,PO_REWARD_HIT_BODY,1,0);
 assert(PO_GameplayRam_GetMacStars(c.ram,PO_RAM_SIZE)==3);
 PO_RewardVM_ApplyOpponentHitMac(&c.reward_vm,c.ram,PO_RAM_SIZE,1);
 assert(PO_GameplayRam_GetMacStars(c.ram,PO_RAM_SIZE)==2);
 PO_RewardVM_OnMacPunchStart(&c.reward_vm,c.ram,PO_RAM_SIZE,PO_REWARD_PUNCH_STAR);
 PO_RewardVM_ApplyMacHitCustom(&c.reward_vm,c.ram,PO_RAM_SIZE,PO_REWARD_HIT_STAR,1,0);
 assert(PO_GameplayRam_GetMacStars(c.ram,PO_RAM_SIZE)==1 && c.ram[0x347]==1);
 PO_StartMatch(&c,4);
 for(int i=0;i<300;++i)PO_RewardVM_ApplyMacHitCustom(&c.reward_vm,c.ram,PO_RAM_SIZE,PO_REWARD_HIT_BODY,0,0);
 assert(PO_GameplayRam_GetMacStars(c.ram,PO_RAM_SIZE)==0);

 puts("PASS: live stars/guards, 56 block reactions, ROM star profiles/counters/cap/loss, contacts and dodges");return 0;
}''')
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
subprocess.run([str(O/'test.exe')],check=True)


