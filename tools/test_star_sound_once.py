"""Compile the real cartridge event bridge: one native sound per star award."""
from pathlib import Path
import json,subprocess

R=Path(__file__).resolve().parents[1];O=R/'build/star-sound-once';O.mkdir(parents=True,exist_ok=True)
main=(R/'src/playable_main.inc').read_text()
begin=main.index('            if(core.sound_id)');end=main.index('            if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT_OVER',begin)
events=main[begin:end]
code=r'''#include <assert.h>
#include <stdio.h>
#include "PunchOutCore.c"
static PunchOutCore core;static PunchOutRenderState frame;static int sounds,at,tick;
static void PO_AudioEffect(u8 channel,u8 effect){if(channel==1 && effect==3){++sounds;at=tick;}}
int main(){
 PO_Init(&core);PO_StartMatch(&core,1);
 core.ram[0x343]=20;core.ram[0x344]=3;core.ram[0x342]=0;
 for(tick=0;tick<40;tick++){
  u8 action=core.mac_action,phase=core.round_flow.phase,count=core.round_flow.count;
  PO_SetInput(&core,0);PO_Frame(&core,&frame);
  EVENTS
 }
 assert(core.mac_stars==1 && sounds==1 && at==3);
 printf("PASS one star sound, native animation cue at update %d\n",at+1);
}'''.replace('EVENTS',events)
(O/'test.c').write_text(code)
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_ATLAS_RENDERER=1','-DPO_DIAGNOSTICS=0','-I'+str(R/'default/playable/host-test'),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
subprocess.run([str(O/'test.exe')],check=True)
(R/'default/playable/star-sound-validation.json').write_text(json.dumps(dict(passed=True,sound_requests=1,stars_awarded=1,native_cue_update=4,credit_sound_retrigger=False),indent=2))
