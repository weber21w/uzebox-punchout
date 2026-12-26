"""Compare attack-pattern RNG side effects with the original $B196 interpreter."""
import hashlib,json,subprocess,sys
from pathlib import Path
from nes_fight_reference import NesFight
from fuzz_fight_reactions import R,source_digest
from test_live_fight_graphics_bridge import write_stubs
B=R/'build/pattern-rng-test';B.mkdir(exist_ok=True)
if not (B/'avr').exists():write_stubs(B)
patterns=[bytes([0x1a,11,0x21,*range(0x91,0x99),1,0x99]),bytes([0x1f,2,0x21,*range(0x91,0x99)]),bytes([0x21,*range(0x91,0x99)]),bytes([0x81,3,9]),bytes([0x18,2,0x17,4,0x21,*range(0x91,0x99)])]
s=(R/'src/PunchOutPatternVM.c').read_text();needle='return PatternReadByteByAddr(vm->body_bank, vm->matchup, vm->stream_addr, (u8)(vm->offset + rel));';assert needle in s
# Only replace the ROM-data transport; retain the production interpreter.
s=s.replace(needle,'return test_stream[(u8)(vm->offset + rel)];')
(B/'Pattern.c').write_text('extern const unsigned char *test_stream;\n'+s)
body='static const unsigned char streams[5][64]={'+','.join('{'+','.join(map(str,p))+'}' for p in patterns)+'};\n'
(B/'replay.c').write_text('''#include <stdio.h>
#include <fcntl.h>
#include <io.h>
#include "PunchOutPatternVM.h"
const unsigned char *test_stream;
'''+body+'''
int main(void){unsigned char in[2],out[4],ram[2048]={0};PO_PatternVM vm;
_setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
while(fread(in,1,2,stdin)==2){PO_PatternVM_ResetForBank(&vm,1,0);test_stream=streams[in[0]];
ram[0x18]=in[1];ram[0x90]=1;PO_PatternVM_Frame(&vm,ram,2048,in[1]);
out[0]=ram[0x18];out[1]=ram[0x90];out[2]=ram[0x39];out[3]=vm.offset;fwrite(out,1,4,stdout);}return 0;}
''')
files=[R/'src'/n for n in ('PunchOutGameplayRam.c','PunchOutBank0Streams.c','PunchOutBank1Streams.c','PunchOutBank2Streams.c','PunchOutBank3Streams.c','PunchOutBank4Streams.c','PunchOutBank5Streams.c')]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1','-I'+str(B),'-I'+str(R/'src'),*map(str,files),str(B/'Pattern.c'),str(B/'replay.c'),'-o',str(B/'test.exe')],check=True)
inputs=bytes(v for i in range(len(patterns)) for seed in range(256) for v in (i,seed));actual=subprocess.check_output([str(B/'test.exe')],input=inputs)
n=NesFight(4);n.cpu.call(0xaa48);count=0
for i,pattern in enumerate(patterns):
 for seed in range(256):
  n.m[0x600:0x640]=pattern+bytes(64-len(pattern));n.m[0x18]=seed;n.m[0x38]=1;n.m[0x39]=1;n.m[0x90]=1;n.m[0x3a]=0;n.m[0x3b]=0;n.m[0x3c]=6
  # IndFuncJump consumes a return address itself; use a real stack sentinel
  # rather than the helper's synthetic JSR-depth counter.
  n.cpu.sp=255;n.cpu.push(0x7e);n.cpu.push(0xff);n.cpu.pc=0xb196;n.cpu.depth=1000
  for _ in range(10000):
   n.cpu.step()
   if n.cpu.pc==0x7f00:break
  else:raise AssertionError(('ROM interpreter did not return',i,seed))
  expected=bytes(n.m[a] for a in (0x18,0x90,0x39,0x3a));got=actual[count*4:count*4+4]
  assert got==expected,(i,seed,list(expected),list(got));count+=1
report=dict(passed=True,cases=count,patterns=[p.hex() for p in patterns],source_sha256=source_digest(),rom_sha256=hashlib.sha256((R/'assets/punchout.nes').read_bytes()).hexdigest(),scope='Production host pattern interpreter vs ROM $B196 using identical test streams; all RNG bytes, branch equality/unconditional, chained consumption, random pose and delay carry.')
(B/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
