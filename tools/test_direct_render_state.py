"""Skipping the redundant render snapshot must preserve every core byte."""
from pathlib import Path
import subprocess,json
R=Path(__file__).resolve().parents[1];O=R/'build/direct-render-state';O.mkdir(parents=True,exist_ok=True)
code=r'''#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "PunchOutCore.c"
static PunchOutCore a,b;static PunchOutRenderState f;
int main(void){
 for(int match=0;match<14;match++){
  PO_Init(&a);PO_StartMatch(&a,match);b=a;
  const unsigned metadata_addresses[]={1,2,3,11,0x13e};unsigned char metadata[5];
  for(int k=0;k<5;k++)metadata[k]=a.ram[metadata_addresses[k]];
  for(int t=0;t<1200;t++){
   unsigned input=t%120<15?PO_INPUT_LEFT:t%120<30?PO_INPUT_UP|PO_INPUT_A:t%120<45?PO_INPUT_DOWN:t%120<60?PO_INPUT_UP|PO_INPUT_B:t%120<75?PO_INPUT_RIGHT:t%120<90?PO_INPUT_START:0;
   PO_SetInput(&a,input);PO_SetInput(&b,input);PO_Frame(&a,&f);PO_Frame(&b,0);
   assert(!memcmp(&a,&b,sizeof a));
   for(int k=0;k<5;k++)assert(a.ram[metadata_addresses[k]]==metadata[k]);
   assert(f.mac_action==b.mac_action && f.mac_action_timer==b.mac_action_timer && f.sound_id==b.sound_id);
   assert(f.fight_graphics_valid==b.fight_graphics.valid && f.fight_graphics_a1==b.fight_graphics.a1 && f.fight_graphics_b0==b.fight_graphics.b0 && f.fight_graphics_b1==b.fight_graphics.b1);
  }
 }
 puts("PASS 16800 complete core-state comparisons; null snapshot preserves gameplay");
}'''
(O/'test.c').write_text(code)
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_ATLAS_RENDERER=1','-DPO_DIAGNOSTICS=0','-I'+str(R/'default/playable/host-test'),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
subprocess.run([str(O/'test.exe')],check=True)
(R/'default/playable/direct-render-state-validation.json').write_text(json.dumps(dict(passed=True,matches=14,updates_per_match=1200,whole_core_comparisons=16800,match_metadata_preserved=True),indent=2))
