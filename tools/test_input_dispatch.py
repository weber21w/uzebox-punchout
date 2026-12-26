"""Compare ready-state input priority and held-direction latch with ROM $8119.

This isolates dispatch before either animation interpreter runs. The logical
port action is translated to its native request ID; sampled RAM is unmodified.
"""
import argparse,itertools,json,subprocess
from pathlib import Path
from screen_capture import CPU,prg
from fuzz_fight_reactions import source_digest
from test_live_fight_graphics_bridge import write_stubs

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--observe',action='store_true');args=parser.parse_args()
R=Path(__file__).resolve().parents[1];O=R/'build/input-dispatch';O.mkdir(exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
(O/'test.c').write_text(r'''
#include <stdio.h>
#include <string.h>
#include <fcntl.h>
#include <io.h>
#include "PunchOutMacActionVM.h"
#include "PunchOutGameplayRam.h"
int main(void){
 _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
 unsigned char input[7],r[2048];PO_MacActionVM vm;PO_RewardVM reward;
 while(fread(input,1,sizeof input,stdin)==sizeof input){
  memset(r,0,sizeof r);memset(&reward,0,sizeof reward);
  PO_GameplayRam_SetMacHearts(r,sizeof r,input[0]?20:0);
  PO_GameplayRam_SetMacStars(r,sizeof r,input[1]?3:0);
  PO_MacActionVM_Init(&vm,r,sizeof r);
  r[0x50]=input[0]?1:2;r[0x6b]=input[2];r[0xd2]=input[3];r[0xd3]=input[4];
  unsigned buttons=input[3];
  for(unsigned j=0;j<3;j++){
   unsigned mask=((unsigned char[]){128,64,16})[j];
   r[0xd5+j*2]=input[6]|((input[5]&(1<<j))?128:0);
   if(input[5]&(1<<j))buttons|=mask;
  }
  PO_MacActionVM_FrameInput(&vm,r,sizeof r,buttons,0,&reward,1);
  unsigned char script[]={0,0x85,0x83,0x8e,0x87,0x8a,0x89,0x8c,0x8b,0x8d};
  putchar(vm.action?script[vm.action]:r[0x50]);putchar(r[0x6b]);putchar(r[0x53]);
  for(unsigned j=0;j<4;j++)putchar(r[0xd3+j*2]);
#ifdef PO_PACKED_BYTES
  putchar(PO_PackedRead(r,0x341));
#else
  putchar(r[0x341]);
#endif
 }
 return 0;
}''')
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0',
 '-I'+str(O),'-I'+str(R/'src'),str(O/'test.c'),
 *[str(R/'src'/f'PunchOut{n}.c') for n in ('MacActionVM','RewardVM','GameplayRam')],
 '-o',str(O/'test.exe')],check=True)
cases=list(itertools.product((0,1),(0,1),(0,1),range(16),(0,1,128,129),range(8),(0,1)))
actual=subprocess.check_output([str(O/'test.exe')],input=b''.join(bytes(c) for c in cases))
assert len(actual)==len(cases)*8
packed=R/'build/match-initializers'
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0',
 '-I'+str(O),'-I'+str(packed),'-I'+str(R/'src'),'-include',str(packed/'PlayableStorage.h'),
 str(O/'test.c'),*[str(packed/f'PunchOut{n}.c') for n in ('MacActionVM','RewardVM','GameplayRam')],
 '-o',str(O/'test-packed.exe')],check=True)
actual_packed=subprocess.check_output([str(O/'test-packed.exe')],input=b''.join(bytes(c) for c in cases))
assert actual_packed==actual,'Packed input dispatch differs from native RAM'
base=bytearray(65536);base[0x8000:0xa000]=prg[11*8192:12*8192]
failures=[];count=0
for i,case in enumerate(cases):
 hearts,stars,latch,dpad,history,pending,low=case
 m=bytearray(base);m[4]=255;m[0x50]=1 if hearts else 2;m[0xbc]=hearts
 m[0x342]=stars*3;m[0x6b]=latch;m[0xd0]=m[0xd2]=dpad;m[0xd3]=history
 for j in range(3):m[0xd5+j*2]=low|(128 if pending&(1<<j) else 0)
 CPU(m).call(0x8119)
 expected=bytes(m[a] for a in (0x50,0x6b,0x53,0xd3,0xd5,0xd7,0xd9,0x341))
 got=actual[i*8:(i+1)*8]
 if got!=expected:
  count+=1
  if len(failures)<20:failures.append(dict(case=case,nes=list(expected),port=list(got)))
report=dict(passed=not count,cases=len(cases),packed_layout_cases=len(cases),mismatches=count,first_differences=failures,
 source_sha256=source_digest(),scope=__doc__.strip())
(O/('before.json' if args.observe else 'validation.json')).write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='first_differences'},indent=2))
if not args.observe:assert report['passed'],failures[:3]
