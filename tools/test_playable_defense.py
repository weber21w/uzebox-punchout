"""Check guard response requests against the original $C319 dispatcher."""
from pathlib import Path
import subprocess,random
from mini6502 import CPU
from extract_opponent_headers import read_prg
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/defense-tests';O.mkdir(exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
(O/'test.c').write_text('''#include <stdio.h>
#include "PunchOutCore.c"
int main(void){PunchOutCore p;int rng,slot,stance,a,b,c,d;while(scanf("%d %d %d %d %d %d %d",&rng,&slot,&stance,&a,&b,&c,&d)==7){memset(&p,0,sizeof(p));p.mac_action=(u8[]){PO_MAC_RIGHT_HEAD,PO_MAC_LEFT_HEAD,PO_MAC_RIGHT_BODY,PO_MAC_LEFT_BODY}[slot];p.ram[0x18]=rng;p.ram[0x90]=1;p.ram[0xAC]=1;p.ram[0x4FF]=stance;p.ram[0x586]=a;p.ram[0x587]=b;p.ram[0x588]=c;p.ram[0x589]=d;OpponentReactToPunch(&p);printf("%d %d %d\\n",p.ram[0x90],p.ram[0xAB],p.ram[0x18]);}return 0;}
''')
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress')) and p.name!='PunchOutCore.c']
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
r=random.Random(749);cases=[(r.randrange(256),r.randrange(4),r.randrange(2),*[r.randrange(256) for _ in range(4)]) for _ in range(4096)]
actual=[tuple(map(int,l.split())) for l in subprocess.check_output([str(O/'test.exe')],input=''.join(' '.join(map(str,c))+'\n' for c in cases),text=True).splitlines()]
rom=read_prg(R/'assets/punchout.nes');expected=[]
for rng,slot,stance,*row in cases:
 m=bytearray(65536);m[0xa000:]=rom[13*8192:];m[0x18]=rng;m[0x74]=slot;m[0x90]=m[0xAC]=m[0xE5]=1;m[0x4FF]=stance;m[0x586:0x58A]=bytes(row);cpu=CPU(m);cpu.call(0xc319);expected.append((m[0x90],m[0xAB],m[0x18]))
assert actual==expected,next((i,cases[i],actual[i],expected[i]) for i in range(len(cases)) if actual[i]!=expected[i])
print('PASS: 4096 guard responses match original state request, counter flag and RNG mutation')
