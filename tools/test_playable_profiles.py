"""Compare timed profile playback to original $B069 for all matches/rounds."""
from pathlib import Path
import subprocess
from mini6502 import CPU
from extract_opponent_headers import MATCHES,read_prg,le16
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/profile-tests';O.mkdir(exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
(O/'test.c').write_text('''#include <stdio.h>
#include <string.h>\n#include <fcntl.h>\n#include <io.h>
#include "PunchOutCore.h"
u8 PO_RamRead8(PunchOutCore *p,u16 a){return p->ram[a];}
void PO_RamWrite8(PunchOutCore *p,u16 a,u8 v){p->ram[a]=v;}
int main(void){_setmode(_fileno(stdout),_O_BINARY);PunchOutCore p;for(int m=0;m<14;++m){memset(&p,0,sizeof(p));p.current_match=m;
for(int r=1;r<=3;++r){p.round=r;for(int t=0;t<180;++t){p.clock_min=(180-t)/60;p.clock_sec=(180-t)%60;PO_FightProfileFrame(&p);fwrite(p.ram+0x500,256,1,stdout);fwrite(p.ram+0x37,1,1,stdout);}}}}
''')
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),str(R/'src/PunchOutFightProfile.c'),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
actual=subprocess.check_output([str(O/'test.exe')]);expected=bytearray();prg=read_prg(R/'assets/punchout.nes')
for name,b,o in MATCHES[:14]:
 m=bytearray(65536);m[0x8000:0xa000]=prg[b*8192:(b+1)*8192];m[0xa000:]=prg[13*8192:]
 ptr=le16(prg,b*8192+o+14);profile=prg[b*8192+ptr-0x8000:b*8192+ptr-0x8000+96]
 for round in range(1,4):
  m[6]=round;m[0x5a0:0x600]=profile;m[0x31:0x35]=profile[72:76];m[0x30]=1;c=CPU(m)
  for t in range(180):
   m[0x311]=192-t
   for _ in range(32):
    old=bytes(m[0x31:0x33]);c.call(0xb069)
    if old==m[0x31:0x33]:break
   expected+=m[0x500:0x600]+m[0x37:0x38]
assert actual==expected,next((i//257,i%257,actual[i],expected[i]) for i in range(len(expected)) if actual[i]!=expected[i])
print('PASS: 7,560 timed profile snapshots match ROM scheduler writes and selector requests')

