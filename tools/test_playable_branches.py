"""Exhaustive frame-script probability branch parity against original $AEAB."""
from pathlib import Path
import subprocess
from mini6502 import CPU
from extract_opponent_headers import read_prg
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/branch-tests';O.mkdir(exist_ok=True)
if not (O/"avr").exists():write_stubs(O)
(O/'test.c').write_text('''#include <stdio.h>
#include "PunchOutFrameCommandVM.c"
int main(void){u8 ram[2048]={0};for(int rng=0;rng<256;++rng)for(int x=0;x<16;++x){ram[0x18]=rng;int carry=BranchCarryLikeAEAB(ram,2048,x);printf("%d %d\\n",carry,ram[0x18]);}return 0;}
''')
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
actual=[tuple(map(int,l.split())) for l in subprocess.check_output([str(O/'test.exe')],text=True).splitlines()]
m=bytearray(65536);m[0xa000:]=read_prg(R/'assets/punchout.nes')[13*8192:];expected=[]
for rng in range(256):
 for x in range(16):
  m[0x18]=rng;c=CPU(m);c.a=x;c.call(0xaeab);expected.append((c.p&1,m[0x18]))
assert actual==expected,next((i,actual[i],expected[i]) for i in range(4096) if actual[i]!=expected[i])
print('PASS: all 4096 frame probability cases match ROM carry and RNG mutation')
