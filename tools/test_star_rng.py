"""Compare every normal-star probability with the original $910B routine."""
from pathlib import Path
import subprocess,json
from mini6502 import CPU
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'build/star-rng-test';O.mkdir(parents=True,exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
(O/'test.c').write_text(r'''
#include <stdio.h>
#include <string.h>
#include "PunchOutRewardVM.h"
#include "PunchOutGameplayRam.h"
int main(void){unsigned char ram[2048];PO_RewardVM vm;
for(int chance=0;chance<16;chance++)for(int seed=0;seed<256;seed++){
 memset(ram,0,sizeof ram);PO_RewardVM_Init(&vm,ram,2048);
 PO_GameplayRam_SetOpponentHealth(ram,2048,40);PO_GameplayRam_SetMacStars(ram,2048,1);
 ram[0x347]=2;ram[0x5b4]=chance;ram[0x18]=seed;
 PO_RewardVM_ApplyMacHitCustom(&vm,ram,2048,PO_REWARD_HIT_BODY,2,100);
 printf("%d %d\n",ram[0x343],ram[0x18]);
}return 0;}
''')
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),str(O/'test.c'),str(R/'src/PunchOutGameplayRam.c'),str(R/'src/PunchOutRewardVM.c'),'-o',str(O/'test.exe')],check=True)
actual=[tuple(map(int,l.split())) for l in subprocess.check_output([str(O/'test.exe')],text=True).splitlines()]
prg=(R/'assets/punchout.nes').read_bytes()[16:];m=bytearray(65536);m[0x8000:0xa000]=prg[7*8192:8*8192]
for chance in range(16):
 for seed in range(256):
  m[0x18]=seed;c=CPU(m);c.a=chance;c.call(0x910b)
  expected=(128 if c.p&CPU.C else 0,m[0x18]);assert actual[chance*256+seed]==expected,(chance,seed,actual[chance*256+seed],expected)
report=dict(passed=True,native_star_probability_cases=4096,native_routine='bank 7:$910B',scope='Portable reward code versus original 6502; full crowd PPU scheduling remains separate.')
(O/'validation.json').write_text(json.dumps(report,indent=2));print(report)

