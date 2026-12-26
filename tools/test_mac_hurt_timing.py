"""Compare production contact/recovery timers with all six original hurt scripts."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from nes_fight_reference import NesFight,capture
from fuzz_fight_states import source_digest
from test_live_fight_graphics_bridge import write_stubs

R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
B=a.output.resolve().parent;B.mkdir(parents=True,exist_ok=True)
if not (B/'avr').exists():write_stubs(B)
source=B/'hurt-timing.c'
source.write_text(r'''
#include <stdio.h>
#include "PunchOutCore.c"
static PunchOutCore po;
static unsigned mode_at(unsigned mode,unsigned tick){
 if(mode<6)return mode;
 return ((mode&1)?tick<=17:tick>=17)?(mode<8?1:2):0;
}
int main(void){
 for(unsigned mode=0;mode<10;++mode)
 for(unsigned guard=0;guard<2;++guard)for(unsigned override=0;override<2;++override)
 for(unsigned script=0x90;script<0x96;++script){
  PO_Init(&po);PO_StartMatch(&po,2);
  po.ram[0x59]=(script-0x90)&~1;
  po.ram[0x5A]=override?script:0;
  po.ram[0xB4]=script&1;po.ram[0xB5]=1;po.ram[0x98]=128;
  po.ram[0x76]=po.ram[0x77]=guard?8:0;
  FightHitRules(&po);
  unsigned selected=po.ram[0x50],duration=po.mac_vm.timer,t=0;
  if(po.mac_action!=PO_MAC_HITSTUN)return 2;
  while(po.ram[0x51]!=0x83 && t<64){++t;po.ram[0x68]=mode_at(mode,t);MacFrame(&po);}
  printf("%u %u %u %u %u %u %u\n",mode,guard,override,script,selected,duration,t);
 }
 return 0;
}
''')
files=[f for f in (R/'src').glob('PunchOut*.c') if not any(s in f.name for s in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
exe=source.with_suffix('.exe')
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1',
 '-I'+str(B),'-I'+str(R/'src'),*map(str,files),str(source),'-o',str(exe)],check=True)
def mode_at(mode,tick):
 if mode<6:return mode
 return (1 if mode<8 else 2) if (tick<=17 if mode&1 else tick>=17) else 0
native={};entry=capture(2)['handoff_ram']
for mode in range(10):
 for script in (0x88,*range(0x90,0x96)):
  n=NesFight(2,entry);n.m[0x50]=script;n.m[0x51]=n.m[0x91]=0x81
  step=n.cpu.step
  def scripted_step():
   # Isolate the live E3 condition input at the original Mac dispatch point.
   if n.cpu.pc==0x8319:n.m[0x68]=mode_at(mode,tick)
   step()
  n.cpu.step=scripted_step
  for tick in range(1,65):
   ram=n.frame(0)
   if ram[0x51]==0x83:break
  else:raise AssertionError(('Original script did not finish',script,mode))
  native[mode,script]=tick
cases=[]
for line in subprocess.check_output([str(exe)],text=True).splitlines():
 mode,guard,override,requested,selected,duration,elapsed=map(int,line.split())
 assert selected==(0x88 if guard else requested),(line,'Wrong reaction selected')
 assert elapsed==native[mode,selected],(line,native[mode,selected])
 assert duration==native[0,selected],(line,'Initial full duration changed')
 cases.append(dict(mode=mode,guard=bool(guard),override=bool(override),requested=requested,selected=selected,updates=elapsed))
assert len(cases)==240
report=dict(passed=True,cases=cases,native_script_durations={f'{mode}:{script:02x}':v for (mode,script),v in native.items()},source_sha256=source_digest(),
 rom_sha256=hashlib.sha256((R/'assets/punchout.nes').read_bytes()).hexdigest(),
 scope='Controlled contact selection and recovery versus original scripts, with six fixed and four changing $68 schedules applied only at Mac dispatch; uninterrupted bout replays are validated separately.')
a.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
