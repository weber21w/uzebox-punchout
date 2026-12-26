from pathlib import Path
import subprocess
R=Path(__file__).resolve().parents[1];T=R/'default/playable/combat-test';T.mkdir(exist_ok=True);cc='C:/mingw32/bin/gcc.exe'
h=r'''
#include <stdio.h>
#include <assert.h>
#include "PunchOutCore.c"
static PunchOutCore c;static PunchOutRenderState f;
static void tick(unsigned b){PO_SetInput(&c,b);PO_Frame(&c,&f);}
static void init(int m){PO_Init(&c);PO_StartMatch(&c,m);for(int n=0;n<4;n++)tick(0);}
int main(void){setbuf(stdout,NULL);
 init(0);tick(PO_INPUT_DOWN);assert(c.mac_action==PO_MAC_BLOCK && c.mac_action_timer==16);
 tick(PO_INPUT_DOWN);assert(c.mac_action_timer==15);tick(PO_INPUT_DOWN);assert(c.mac_action_timer==14);
 for(int n=0;n<30;n++)tick(PO_INPUT_DOWN);assert(c.mac_action==PO_MAC_BLOCK);
 tick(0);tick(PO_INPUT_DOWN);assert(c.mac_action==PO_MAC_BLOCK);
 init(0);tick(PO_INPUT_DOWN);tick(0);tick(0);tick(PO_INPUT_DOWN);assert(c.mac_action==PO_MAC_DUCK);
 init(0);tick(PO_INPUT_DOWN);for(int n=0;n<3;n++)tick(PO_INPUT_DOWN);
 tick(PO_INPUT_A|PO_INPUT_UP);assert(c.mac_action==PO_MAC_RIGHT_HEAD);
 for(int strength=1;strength<=16;strength++){
  init(0);StartMacAction(&c,PO_MAC_BLOCK,13);PO_GameplayRam_SetMacStars(c.ram,PO_RAM_SIZE,2);
  c.ram[0x98]=128;c.ram[0xB5]=strength;FightHitRules(&c);
  assert(c.ram[0x98]==(strength<=8?1:3));assert(c.mac_stamina==(strength<=8?94:104-strength-c.ram[0x5af]));
  if(strength<=8)assert(c.mac_hearts==19 && c.mac_stars==2);
 }
 init(0);StartMacAction(&c,PO_MAC_BLOCK,13);PO_GameplayRam_SetMacEnergy(c.ram,PO_RAM_SIZE,1);
 c.ram[0x98]=128;c.ram[0xB5]=4;FightHitRules(&c);assert(c.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT);

 init(0);StartMacAction(&c,PO_MAC_LEFT_BODY,4);
 tick(PO_INPUT_A);assert(c.mac_action==PO_MAC_LEFT_BODY);
 tick(PO_INPUT_A);tick(PO_INPUT_A);tick(PO_INPUT_A);
 assert(c.mac_action==PO_MAC_RIGHT_BODY && c.mac_action_timer==23);
 for(int n=0;n<23;n++)tick(PO_INPUT_A);
 assert(c.mac_action==PO_MAC_NEUTRAL); /* Held button does not auto-repeat. */
 init(0);StartMacAction(&c,PO_MAC_LEFT_BODY,4);tick(PO_INPUT_A);
 tick(0);tick(0);tick(0);assert(c.mac_action==PO_MAC_NEUTRAL);
 init(5);c.ram[0x90]=0x99;unsigned count=0,finished=0,released=0,dizzy=0;

 for(int n=0;n<1000;n++){
  tick(released?0:PO_INPUT_DOWN);if(released)--released;
  if(count==5 && c.ram[0xa1]==204)dizzy=1;
  if(c.ram[0x98] && !(c.ram[0x98]&128)){assert(c.ram[0x98]==1);++count;released=3;}
  if(n>10 && (c.ram[0x90]&127)!=0x19){finished=n;break;}
 }
 assert(count==5 && finished && dizzy && c.mac_stamina==86);printf("Tiger: five blocks, normal state after %u fields\n",finished);printf("Tiger exit state=%u opening=%u\n",c.ram[0x90],c.ram[0x4a]);
 for(int match=0;match<14;match++)if(match!=4){
  init(match);c.ram[0x4a]=24;c.ram[0x4b]=0;StartMacAction(&c,PO_MAC_LEFT_HEAD,12);c.ram[0xb7]=0;
  ApplyMacPunchHit(&c,PO_REWARD_HIT_HEAD,0);
  assert(c.ram[0x90]==0x92 && c.ram[0x4a]==32 && c.ram[0x4b]>0);
  int remaining=c.ram[0x4b];if(match==3 && remaining==1)++remaining;
  for(int n=0;n<remaining;n++){StartMacAction(&c,PO_MAC_LEFT_HEAD,12);c.ram[0xb7]=0;PO_GameplayRam_SetOpponentHealth(c.ram,PO_RAM_SIZE,96);ApplyMacPunchHit(&c,PO_REWARD_HIT_HEAD,0);}
  assert(!c.ram[0x4a] && !c.ram[0x4b] && c.ram[0x90]==0x8e);
 }
 init(0);PO_GameplayRam_SetMacStars(c.ram,PO_RAM_SIZE,1);tick(PO_INPUT_START);assert(c.mac_action_timer==77);
 int active=0;for(int n=1;n<=77;n++){PO_MacActionVM_FrameInput(&c.mac_vm,c.ram,PO_RAM_SIZE,0,0,&c.reward_vm,1);if(PO_MacActionVM_PunchIsActive(&c.mac_vm)){assert(n==43);active++;}}
 assert(active==1 && c.mac_vm.action==PO_MAC_NEUTRAL);

 for(int match=0;match<14;match++){
  init(match);PO_GameplayRam_SetMacEnergy(c.ram,PO_RAM_SIZE,20);c.mac_stamina=20;
  PO_GameplayRam_SetClock(c.ram,PO_RAM_SIZE,0,0,0);c.ram[0x307]=0;
  StartMacAction(&c,PO_MAC_RIGHT_BODY,17);tick(0);
  assert(c.round_flow.phase==PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS && c.round_flow.timer==78);
  unsigned pose=c.ram[0xa1],bells=0,health=0;
  for(int n=1;n<=78;n++){
   tick(PO_INPUT_SELECT);assert(c.mac_action==PO_MAC_RIGHT_BODY && c.mac_action_timer==17 && c.ram[0xa1]==pose);
   if(n==1){health=c.mac_stamina;assert(health>20 && health<=95);}
   assert(c.mac_stamina==health);
   if(c.ram[0xf0]==12){assert(n==14);bells++;c.ram[0xf0]=0;}
   assert(c.round_flow.phase==PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS);
  }
  assert(bells==1 && !c.round_flow.timer);tick(0);assert(c.round==2);
  PO_GameplayRam_SetClock(c.ram,PO_RAM_SIZE,0,0,0);c.ram[0x307]=0;tick(0);tick(PO_INPUT_SELECT);
  assert(c.mac_stamina==health); /* One recovery per bout. */
 }

 /* Don I must sustain alternating punches beyond the ordinary stun count. */
 init(3);c.ram[0x4a]=24;c.ram[0x4b]=0;
 assert(c.ram[0x5c4]==96);
 for(int n=0;n<40;n++){
  StartMacAction(&c,n&1?PO_MAC_RIGHT_HEAD:PO_MAC_LEFT_HEAD,12);
  c.ram[0xb6]=c.ram[0xb7]=0;
  PO_GameplayRam_SetOpponentHealth(c.ram,PO_RAM_SIZE,96);
  ApplyMacPunchHit(&c,PO_REWARD_HIT_HEAD,0);
  assert(c.ram[0x4a]==32 && c.ram[0x4b] && c.ram[0x4c]);
 }
 /* Repeating the last hand disables the loop; one final link then ends it. */
 ApplyMacPunchHit(&c,PO_REWARD_HIT_HEAD,0);assert(!c.ram[0x4c]);
 ApplyMacPunchHit(&c,PO_REWARD_HIT_HEAD,0);assert(!c.ram[0x4a] && !c.ram[0x4b]);
 for(int match=0;match<14;match++){
  init(match);c.ram[0x90]=0x99;c.opponent_phase=PO_OPP_PHASE_IDLE;
  ApplyOpponentHit(&c,255);
  for(int n=0;n<120;n++){
   tick(0);assert(c.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT);
   assert((c.ram[0x90]&127)==1 && c.opponent_phase==PO_OPP_PHASE_IDLE);
   assert(c.opponent_action==PO_OPP_IDLE && !c.mac_stamina);
  }
 }
 init(4);assert(c.ram[0x5af]==20);
 for(int n=0;n<1500;n++){
  unsigned old=c.mac_stamina,strength=c.ram[0xb5];tick(0);
  if(c.mac_stamina<old){printf("Hippo clean hit: health %u -> %u, damage %u, strength %u, bonus %u\n",old,c.mac_stamina,old-c.mac_stamina,c.ram[0xb5],c.ram[0x5af]);break;}
 }
 puts("PASS: Don I forty-hit alternating chain and same-hand exit; fourteen opponent idle/count paths");
 puts("PASS: guard startup/hold/duck/cancel, guard damage and knockout, Tiger exit, bounded combo stun, star contact timing");return 0;
}
'''
(T/'combat-test.c').write_text(h)
sources=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
subprocess.run([cc,'-std=c99','-O2','-DPO_ATLAS_RENDERER=1','-DPO_DIAGNOSTICS=0','-I'+str(R/'default/playable/host-test'),'-I'+str(R/'src'),*map(str,sources),str(T/'combat-test.c'),'-o',str(T/'combat-test.exe')],check=True)
subprocess.run([str(T/'combat-test.exe')],check=True)
