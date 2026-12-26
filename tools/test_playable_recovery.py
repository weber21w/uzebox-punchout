"""Behavioral regressions for guard counters, reaction duration and Hippo rounds."""
from pathlib import Path
import subprocess
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/recovery-tests';O.mkdir(exist_ok=True)
if not (O/"avr").exists():write_stubs(O)
(O/'test.c').write_text(r'''
#include <assert.h>
#include <stdio.h>
#include "PunchOutCore.h"
#include "PunchOutOpponents.h"
static PunchOutCore c,p;static PunchOutRenderState f;
static void tick(unsigned input){PO_SetInput(&c,input);PO_Frame(&c,&f);}
int main(void){setbuf(stdout,NULL);
 PO_Init(&c);PO_StartMatch(&c,0);c.ram[0x301]=1;
 for(int i=0;i<30;++i)tick(0);
 assert(c.clock_min==3 && c.clock_sec==0 && c.ram[0x306]==0 && c.ram[0x307]==0);
 c.ram[0x301]=0;for(int i=0;i<21;++i)tick(0);
 assert(c.clock_min==2 && c.clock_sec==59);
 puts("Script clock pause survives core frames and resumes at ROM cadence");
 PO_Init(&c);PO_StartMatch(&c,3);int guard=0,attack=0;
 for(int i=0;i<500;++i){tick(i==0?PO_INPUT_A|PO_INPUT_UP:0);if((c.ram[0x90]&127)==5)guard=1;if(c.mac_stamina<96)attack=1;}
 printf("Don bait: block=%d attack=%d health=%d\n",guard,attack,c.mac_stamina);assert(guard && attack);
 PO_Init(&c);PO_StartMatch(&c,4);int opened=0,trigger=0;
 for(int i=0;i<1800 && !opened;++i){p=c;for(int t=0;t<11;++t){PO_SetInput(&p,t==0?PO_INPUT_A|PO_INPUT_UP:0);PO_Frame(&p,&f);}if(p.bank1_contact_vm.belly_open_timer){for(int t=0;t<11;++t)tick(t==0?PO_INPUT_A|PO_INPUT_UP:0);opened=1;trigger=i;}else tick(0);}
 assert(opened);int hits=0,closed=0,last=c.opponent_stamina;
 for(int i=0;i<600;++i){tick(i%22==14?PO_INPUT_B:0);if(c.opponent_stamina<last){++hits;last=c.opponent_stamina;}if(!c.bank1_contact_vm.belly_open_timer){closed=1;break;}}
 printf("Hippo opening at=%d hits=%d health=%d closed=%d\n",trigger,hits,c.opponent_stamina,closed);assert(hits>0 && hits<=4 && c.opponent_stamina>=84 && closed);
 PO_GameplayRam_RecordOpponentKnockdown(c.ram,PO_RAM_SIZE,48);PO_RoundFlow_StartOpponentKnockdown(&c.round_flow,c.ram,PO_RAM_SIZE);
 for(int i=0;i<1100 && c.round_flow.phase!=PO_ROUND_FLOW_PHASE_FIGHT_OVER;++i){tick(0);assert(c.round_flow.phase!=PO_ROUND_FLOW_PHASE_FIGHT);}
 assert(c.round_flow.winner==PO_ROUND_FLOW_WIN_MAC);printf("Hippo first knockdown: count=%d winner=%d\n",c.round_flow.count,c.round_flow.winner);
 PO_Init(&c);c.ram[0x97]=1;int stun=0;
 for(int i=0;i<10;++i)tick(i==0?PO_INPUT_B:0);
 assert(c.opponent_stamina<96);
 while(c.opponent_phase==PO_OPP_PHASE_STUN && stun<500){tick(0);++stun;}
 printf("Joe scripted hit recovery: %d remaining frames\n",stun);assert(stun>18 && stun<500);
 PO_Init(&c);int damage=0,last_hit=-1;
 for(int i=0;i<720;++i){tick(i%20==0?PO_INPUT_B:0);if(c.opponent_stamina<96){damage=1;if(last_hit<0)last_hit=i;}}
 printf("Joe mash 12 sec: health=%d phase=%d first_hit=%d\n",c.opponent_stamina,c.round_flow.phase,last_hit);assert(c.round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT && c.opponent_stamina>0);
 PO_Init(&c);int landed=0;
 for(int i=0;i<1800;++i){unsigned old=c.opponent_stamina;tick(i%80==0?PO_INPUT_UP|PO_INPUT_A:0);if(c.opponent_stamina<old)++landed;}
 printf("Joe varied head attacks: hits=%d health=%d\n",landed,c.opponent_stamina);assert(landed>0);
 puts("PASS: guard counter, bounded Hippo opening, first-down KO and no twelve-second mash win");}
''')
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
subprocess.run([str(O/'test.exe')],check=True)
