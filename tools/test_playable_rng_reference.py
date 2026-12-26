"""Native RNG calculation and frame-end state preservation versus the original $85E9 routine, both carry states."""
from pathlib import Path
import subprocess,random,json
from screen_capture import Memory,CPU
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/rng-reference';O.mkdir(exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
(O/'test.c').write_text(r'''#include <stdio.h>
#include <fcntl.h>
#include <io.h>
#include "PunchOutCore.c"
static PunchOutCore core;
int main(void){unsigned char in[3],out[2];_setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);while(fread(in,1,3,stdin)==3){core.fight_frame=(unsigned char)(in[0]-1);core.input_prev=in[1];core.ram[0x19]=in[2];core.input_now=in[1]^255;out[0]=NextRng(&core);SyncNamedStateToRam(&core);out[1]=core.ram[0x19];fwrite(out,1,2,stdout);}return 0;}
''')
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
exe=O/'test.exe';subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(exe)],check=True)
m=Memory();m[0xa000]=7;c=CPU(m);randomizer=random.Random(0x85e9)
cases=[tuple(v if k==j else 0 for k in range(3)) for j in range(3) for v in range(256)]+[tuple(randomizer.randrange(256) for _ in range(3)) for _ in range(4096)]
inputs=bytearray();expected=bytearray()
for carry in (0,1):
 for frame,buttons,state in cases:
  m[0x1e]=frame;m[0xd0]=buttons;m[0x19]=state;c.p=carry;c.call(0x85e9)
  inputs+=bytes((frame,buttons,state));expected+=bytes((m[0x18],m[0x19]))
actual=subprocess.check_output([str(exe)],input=inputs)
assert actual==expected,next((i//2 for i,(a,b) in enumerate(zip(actual,expected)) if a!=b),'length mismatch')
report={'passed':True,'cases':len(cases)*2,'scope':'All 256 single-input basis values, 4096 mixed samples, both incoming carries; outputs $18 and $19. Includes SyncNamedStateToRam with differing current buttons to detect accumulator clobber. Menu/intro advancement and initial fight phase are separate.'}
(O/'validation.json').write_text(json.dumps(report,indent=2));print(report)
