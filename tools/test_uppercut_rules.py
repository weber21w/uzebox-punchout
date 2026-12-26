"""Compare production uppercut response/counter helpers with original ROM code."""
import argparse,itertools,json,subprocess
from pathlib import Path
from screen_capture import CPU,prg
from test_live_fight_graphics_bridge import write_stubs
from fuzz_fight_reactions import source_digest
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--observe',action='store_true');args=parser.parse_args()
R=Path(__file__).resolve().parents[1];O=R/'build/uppercut-rules';O.mkdir(exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
fields=(0x90,0x99,0x4fd,0xab,0x341,0x342,0x348)
(O/'test.c').write_text(r'''
#include <stdio.h>
#include <string.h>
#include <fcntl.h>
#include <io.h>
#include "PunchOutCore.c"
static PunchOutCore c;
int main(void){
 _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
 int mode;unsigned char raw[2048];
 while((mode=getchar())!=EOF){
  if(fread(raw,1,sizeof raw,stdin)!=sizeof raw)return 2;
  memset(&c,0,sizeof c);memcpy(c.ram,raw,sizeof raw);
  if(mode==0){if(c.ram[0x74]&128)c.ram[0x74]=4;DefenseRequestFrame(&c);}
  else if(mode==1)StarAwardFrame(&c);
  else PO_RewardVM_OnMacPunchStart(&c.reward_vm,c.ram,PO_RAM_SIZE,PO_REWARD_PUNCH_STAR);
  unsigned addresses[]={0x90,0x99,0x4fd,0xab,0x341,0x342,0x348};
  for(unsigned i=0;i<sizeof addresses/sizeof *addresses;i++)putchar(c.ram[addresses[i]]);
 }
 return 0;
}''')
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(n in p.name for n in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1',
 '-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
cases=[];counts=[0,0,0]
def add(mode,r,label):cases.append((mode,bytes(r),label));counts[mode]+=1
for slot,budget,special,delay,busy,combo in itertools.product((0,1,2,3,128),(0,1,2,255),(0,1,7,9,255),(0,1,50,128,255),(0,1),(0,1)):
 r=bytearray(2048);r[0x74]=slot;r[0x348]=budget;r[0x3cb]=special;r[0x4fd]=delay;r[0x97]=busy;r[0x4a]=combo
 r[0x99]=1;r[0x90]=1;r[0x4ff]=1;r[0x5b9:0x5bc]=bytes((20,30,40));r[0x586:0x58a]=bytes((255,))*4
 add(0,r,[slot,budget,special,delay,busy,combo])
for stars,delta,budget,profile in itertools.product(range(4),(1,255),(0,1,2,255),(1,3,8,16)):
 r=bytearray(2048);r[0x340]=1;r[0x342]=stars;r[0x341]=delta;r[0x348]=budget;r[0x5b3]=profile
 add(1,r,[stars,delta,budget,profile])
for stars,budget in itertools.product(range(4),(0,1,2,255)):
 r=bytearray(2048);r[0x342]=stars;r[0x348]=budget;r[0xd9]=128
 add(2,r,[stars,budget])
actual=subprocess.check_output([str(O/'test.exe')],input=b''.join(bytes((mode,))+r for mode,r,label in cases))
assert len(actual)==len(cases)*len(fields)
base=bytearray(65536);base[0xa000:]=prg[13*8192:]
differences=[];mismatches=[0,0,0]
for i,(mode,raw,label) in enumerate(cases):
 m=bytearray(base);m[:2048]=raw
 bank=11 if mode==2 else 7;m[0x8000:0xa000]=prg[bank*8192:(bank+1)*8192]
 CPU(m).call((0xc2f7,0x8974,0x8164)[mode])
 expected=bytes(m[a] for a in fields);got=actual[i*len(fields):(i+1)*len(fields)]
 if got!=expected:
  mismatches[mode]+=1
  if len(differences)<24:differences.append(dict(mode=mode,case=label,nes=list(expected),port=list(got)))
report=dict(passed=not any(mismatches),cases=sum(counts),response_cases=counts[0],star_commit_cases=counts[1],star_start_cases=counts[2],
 mismatches_by_mode=mismatches,first_differences=differences,source_sha256=source_digest(),
 scope='Ready uppercut/normal windup responses, response-budget refill on star commit, and budget spending at uppercut start. Profile refill values are positive, as in all 14 ROM profiles.')
(O/('before.json' if args.observe else 'validation.json')).write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='first_differences'},indent=2))
if not args.observe:assert report['passed'],differences[:3]
