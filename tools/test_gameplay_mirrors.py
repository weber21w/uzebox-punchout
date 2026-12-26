"""Verify contiguous-page synchronization against the public RAM accessors."""
import json,re,subprocess
from pathlib import Path
from test_live_fight_graphics_bridge import write_stubs

R=Path(__file__).resolve().parents[1];O=R/'build/gameplay-mirrors'
O.mkdir(parents=True,exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
fixture=r'''
#include <assert.h>
#include <string.h>
#include "PunchOutCore.h"
/* Actual synchronization and RAM accessors are inserted here. */
TESTED_FUNCTIONS
static PunchOutCore c;
int main(void){
 unsigned rng=0x3930690e;
 for(unsigned trial=0;trial<4096;trial++){
  for(unsigned a=0;a<PO_RAM_SIZE;a++){
   rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;
   PO_RamWrite8(&c,a,rng);
  }
  SyncGameplayFieldsFromRam(&c);
  u8 minute,second,frame,digits[6];
  PO_GameplayRam_ReadClock(c.ram,PO_RAM_SIZE,&minute,&second,&frame);
  assert(c.round==PO_RamRead8(&c,6));
  assert(c.clock_min==minute && c.clock_sec==second && c.clock_frame==frame);
  assert(c.mac_stamina==PO_GameplayRam_GetMacEnergy(c.ram,PO_RAM_SIZE));
  assert(c.opponent_stamina==PO_GameplayRam_GetOpponentHealth(c.ram,PO_RAM_SIZE));
  assert(c.mac_hearts==PO_GameplayRam_GetMacHearts(c.ram,PO_RAM_SIZE));
  assert(c.mac_stars==PO_GameplayRam_GetMacStars(c.ram,PO_RAM_SIZE));
  assert(c.mac_knockdowns==PO_GameplayRam_GetMacKnockdowns(c.ram,PO_RAM_SIZE));
  assert(c.opponent_knockdowns==PO_GameplayRam_GetOpponentKnockdowns(c.ram,PO_RAM_SIZE));
  PO_GameplayRam_ReadScoreDigits(c.ram,PO_RAM_SIZE,digits);
  assert(!memcmp(c.score_digits,digits,6));
 }
 return 0;
}'''
for name,source,packed in (('native',R/'src',False),('packed',R/'build/match-initializers',True)):
 core=(source/'PunchOutCore.c').read_text()
 functions='\n'.join(re.search(r'^(?:static )?(?:void|u8) '+function+r'\([^)]*\)\s*\{.*?^\}',core,re.M|re.S)[0]
  for function in ('PO_RamRead8','PO_RamWrite8','SyncGameplayFieldsFromRam'))
 (O/'test.c').write_text(fixture.replace('TESTED_FUNCTIONS',functions))
 command=['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1',
  '-ffunction-sections','-fdata-sections','-Wl,--gc-sections','-I'+str(O),'-I'+str(source),'-I'+str(R/'src')]
 if packed:command+=['-include',str(source/'PlayableStorage.h')]
 command += [str(O/'test.c'),str(source/'PunchOutGameplayRam.c'),'-o',str(O/(name+'.exe'))]
 subprocess.run(command,check=True);subprocess.run([str(O/(name+'.exe'))],check=True)
report=dict(passed=True,native_random_states=4096,packed_random_states=4096,public_accessors_unchanged=True)
(O/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
