"""Long fight traces for signature move scheduling and script progress."""
from pathlib import Path
import subprocess
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/special-tests';O.mkdir(exist_ok=True)
if not (O/"avr").exists():write_stubs(O)
(O/'test.c').write_text(r'''#include <stdio.h>
#include <assert.h>
#include "PunchOutCore.h"
#include "PunchOutGameplayRam.h"
static PunchOutCore c,probe;static PunchOutRenderState f;
int main(void){setbuf(stdout,NULL);
 for(int m=0;m<14;++m){
  PO_Init(&c);PO_StartMatch(&c,m);unsigned seen[128]={0};unsigned art[256]={0};int special_frames=0;
  for(int i=0;i<10700;++i){
   PO_GameplayRam_SetMacEnergy(c.ram,PO_RAM_SIZE,96);
   PO_SetInput(&c,0);PO_Frame(&c,&f);++seen[c.ram[0x90]&127];
   if((c.ram[0x90]&127)==(m==2 || m==9 ? 0x1A:0x19) && f.fight_graphics_valid){art[f.fight_graphics_a1]=1;++special_frames;}
  }
  printf("match=%d state=%02x pc=%02x stream=%04x pattern=%04x offset=%d states:",m,c.ram[0x90],c.ram[0x93],c.ram[0x94]|c.ram[0x95]<<8,c.bank0_pattern_vm.stream_addr,c.bank0_pattern_vm.offset);
  if(m==2)assert(seen[0x18] && seen[0x1A]);
  if(m==5 || m==6 || m==12)assert(seen[0x19]);
  if(m==9)assert(seen[0x1A]);
  if(m==2 || m==5 || m==6 || m==9 || m==12){int poses=0;for(int a=0;a<256;++a)poses+=art[a];printf(" special_frames=%d selectors=%d",special_frames,poses);assert(poses>=2);}
  for(int i=0;i<128;++i)if(seen[i])printf(" %02x:%u",i,seen[i]);puts("");
 }
 PO_Init(&c);PO_StartMatch(&c,4);int opened=0,body=0,shorts=0;
 for(int frame=0;frame<1800 && !opened;++frame){
  probe=c;
  for(int t=0;t<10;++t){PO_SetInput(&probe,t==0?PO_INPUT_A|PO_INPUT_UP:0);PO_Frame(&probe,&f);}
  if(probe.bank1_contact_vm.belly_open_timer){
   for(int t=0;t<10;++t){PO_SetInput(&c,t==0?PO_INPUT_A|PO_INPUT_UP:0);PO_Frame(&c,&f);}
   opened=1;assert(c.opponent_stamina==96);break;
  }
  PO_GameplayRam_SetMacEnergy(c.ram,PO_RAM_SIZE,96);PO_SetInput(&c,0);PO_Frame(&c,&f);
 }
 assert(opened);
 for(int i=0;i<100;++i){
  PO_SetInput(&c,i%22==14?PO_INPUT_B:0);PO_Frame(&c,&f);
  if(f.fight_graphics_a1==12 || f.fight_graphics_a1==132 || f.fight_graphics_a1==26 || f.fight_graphics_a1==28)shorts=1;
  if(c.opponent_stamina<96)body=1;
 }
 printf("Hippo mouth=%d shorts=%d belly_damage=%d health=%d\n",opened,shorts,body,c.opponent_stamina);
 assert(shorts && body);
 PO_Init(&c);PO_StartMatch(&c,6);int charge_counter=0,windows=0,min_health=96;
 for(int frame=0;frame<10700 && !charge_counter;++frame){
  if(c.ram[0xBA]){++windows;}
  if((c.ram[0x90]&127)==0x19){
   probe=c;
   for(int t=0;t<10;++t){PO_SetInput(&probe,t==0?PO_INPUT_B:0);PO_Frame(&probe,&f);}
   if(probe.opponent_stamina<min_health)min_health=probe.opponent_stamina;
   if(probe.opponent_stamina==0){
    for(int t=0;t<10;++t){PO_SetInput(&c,t==0?PO_INPUT_B:0);PO_Frame(&c,&f);}
    charge_counter=1;assert(c.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT);break;
   }
  }
  PO_GameplayRam_SetMacEnergy(c.ram,PO_RAM_SIZE,96);PO_SetInput(&c,0);PO_Frame(&c,&f);
 }
 printf("windows=%d minhealth=%d\n",windows,min_health);assert(charge_counter);puts("Bull charge: timed body punch causes immediate knockdown");
 puts("PASS: signature animations, Hippo weakness and Bull charge counter");
}''')
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
subprocess.run([str(O/'test.exe')],check=True)
