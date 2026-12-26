"""Compare production heart losses with $843E, including low-heart underflow.

The port commits the HUD immediately. Compare queued decimal targets exactly,
and require zero displayed hearts when the native helper requests exhaustion.
"""
import json,subprocess
from pathlib import Path
from test_live_fight_graphics_bridge import write_stubs
from capture_bout_intros import CPU,prg

R=Path(__file__).resolve().parents[1];O=R/'build/incoming-hearts'
O.mkdir(parents=True,exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
(O/'test.c').write_text(r'''
#include <stdio.h>
#include <assert.h>
#include <string.h>
#include <fcntl.h>
#include <io.h>
#include "PunchOutRewardVM.h"
#include "PunchOutGameplayRam.h"
int main(void){
 _setmode(_fileno(stdout),_O_BINARY);
 unsigned char r[2048];PO_RewardVM vm;
 for(unsigned size=0;size<0x329;size++){
  memset(r,0xa5,sizeof r);memset(&vm,0,sizeof vm);
  PO_RewardVM_OnMiss(&vm,r,size);
  for(unsigned a=0;a<sizeof r;a++)assert(r[a]==0xa5);
 }
 for(int loss=1;loss<=3;loss+=2)for(int hearts=0;hearts<100;hearts++){
  memset(r,0,sizeof r);memset(&vm,0,sizeof vm);
  PO_GameplayRam_SetMacHearts(r,sizeof r,hearts);r[0x36]=0x81;
#ifdef PO_PACKED_BYTES
  PO_PackedWrite(r,0x328,32);PO_PackedWrite(r,0x32a,64);
  PO_PackedWrite(r,0x5a3,32);PO_PackedWrite(r,0x5a4,64);
#else
  r[0x328]=32;r[0x32a]=64;r[0x5a3]=32;r[0x5a4]=64;
#endif
  PO_GameplayRam_SetMacEnergy(r,sizeof r,96);
  PO_GameplayRam_SetMacStars(r,sizeof r,2);
  if(loss==1)PO_RewardVM_OnMiss(&vm,r,sizeof r);
  else PO_RewardVM_ApplyOpponentHitMac(&vm,r,sizeof r,9);
#ifdef PO_PACKED_BYTES
  unsigned char native[2048];
  for(unsigned a=0;a<sizeof native;a++)native[a]=PO_PackedRead(r,a);
  fwrite(native,1,sizeof native,stdout);
#else
  fwrite(r,1,sizeof r,stdout);
#endif
 }
 return 0;
}''')
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0',
 '-I'+str(O),'-I'+str(R/'src'),str(O/'test.c'),str(R/'src/PunchOutRewardVM.c'),
 str(R/'src/PunchOutGameplayRam.c'),'-o',str(O/'test.exe')],check=True)
# Use files here: Windows text-mode stdout would translate newline bytes.
with (O/'actual.bin').open('wb') as output:subprocess.run([str(O/'test.exe')],stdout=output,check=True)
actual=(O/'actual.bin').read_bytes()
assert len(actual)==200*2048,len(actual)
packed=R/'build/match-initializers'
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0',
 '-I'+str(O),'-I'+str(packed),'-I'+str(R/'src'),'-include',str(packed/'PlayableStorage.h'),
 str(O/'test.c'),str(packed/'PunchOutRewardVM.c'),str(packed/'PunchOutGameplayRam.c'),
 '-o',str(O/'test-packed.exe')],check=True)
with (O/'packed.bin').open('wb') as output:subprocess.run([str(O/'test-packed.exe')],stdout=output,check=True)
packed_bytes=(O/'packed.bin').read_bytes()
assert len(packed_bytes)==len(actual)
for i in range(200):
 for a in (*range(256),*range(0x300,0x400),*range(0x4d0,0x600)):
  assert packed_bytes[i*2048+a]==actual[i*2048+a],('packed',i,hex(a))
base=bytearray(65536);base[0x8000:0xa000]=prg[7*8192:8*8192]
cases=0
for loss in (1,3):
 for hearts in range(100):
  m=bytearray(base);m[0x323]=hearts//10;m[0x324]=hearts%10;m[0xbc]=bool(hearts);m[0x36]=0x81
  cpu=CPU(m);cpu.a=loss;cpu.call(0x843e)
  a=actual[cases*2048:(cases+1)*2048];cases+=1
  expected=(m[0x321],m[0x322]) if hearts else (0,0)
  assert tuple(a[0x321:0x323])==expected,(hearts,loss,expected,list(a[0x321:0x323]))
  assert a[0xbc]==m[0xbc] and a[0x36]==m[0x36],(hearts,loss,'exhaustion')
  assert a[0x323]*10+a[0x324]==max(0,hearts-loss)
  if hearts and hearts<=loss:assert a[0x328]==32
  if loss==3:assert a[0x391]==87 and a[0x342]==2 and a[0x341]==255
report=dict(passed=True,cases=cases,packed_layout_cases=cases,undersized_buffers_unchanged=True,rom_decimal_targets=True,exhaustion=True,
 clean_hit_cost=3,block_or_miss_cost=1,normal_damage_and_queued_star_loss=True)
(O/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
