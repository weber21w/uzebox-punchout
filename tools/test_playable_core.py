from pathlib import Path
import re,subprocess,sys,shutil,json
R=Path(__file__).resolve().parents[1];O=R/'default/playable';T=O/'host-test';T.mkdir(exist_ok=True)
sys.path.insert(0,str(R/'tools'))
from test_live_fight_graphics_bridge import write_stubs
if not (T/'avr').exists():write_stubs(T)
sources=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
packed=T/'packed';packed.mkdir(exist_ok=True)
for p in (R/'src').glob('*.h'):
 s=p.read_text()
 if p.name=='PunchOutCore.h':s=s.replace('u8 ram[PO_RAM_SIZE];','u8 ram[816];')
 (packed/p.name).write_text(s)
storage=(R/'src/PlayableStorage.h').read_text()
(packed/'PlayableStorage.h').write_text(storage)
for p in sources:
 s=p.read_text()
 s=re.sub(r'(po->ram|ram)\[([^\]]+)\]\s*=\s*([^;]+);',r'PO_PackedWrite(\1, \2, \3);',s)
 s=re.sub(r'(po->ram|ram)\[([^\]]+)\]',r'PO_PackedRead(\1, \2)',s)
 s=s.replace('memset(po->ram, 0, PO_RAM_SIZE)','memset(po->ram, 0, PO_PACKED_BYTES)')
 (packed/p.name).write_text('#include "PlayableStorage.h"\n'+s)
h=r'''
#include <stdio.h>
#include <assert.h>
#include "PunchOutBank0Scheduler.h"
#include "PunchOutBank1Scheduler.h"
#include "PunchOutBank2Scheduler.h"
#include "PunchOutBank3Scheduler.h"
#include "PunchOutBank4Scheduler.h"
#include "PunchOutBank5Scheduler.h"

#include <stdint.h>
#include <string.h>
#include "PunchOutCore.h"
static PunchOutCore c,copy;static PunchOutRenderState f;static uint32_t rng=1234567;
static uint64_t hash;
static void add(const void *p,unsigned n){const unsigned char *s=p;while(n--){hash^=*s++;hash*=1099511628211ULL;}}
int main(void){for(unsigned m=0;m<14;++m)for(unsigned scenario=0;scenario<4;++scenario){
 memset(&c,0,sizeof(c));memset(&f,0,sizeof(f));PO_Init(&c);PO_StartMatch(&c,m);
 assert(PO_Bank0SchedulerHasData(c.opponent_body_bank,c.opponent_matchup) || PO_Bank1SchedulerHasData(c.opponent_body_bank,c.opponent_matchup) || PO_Bank2SchedulerHasData(c.opponent_body_bank,c.opponent_matchup) || PO_Bank3SchedulerHasData(c.opponent_body_bank,c.opponent_matchup) || PO_Bank4SchedulerHasData(c.opponent_body_bank,c.opponent_matchup) || PO_Bank5SchedulerHasData(c.opponent_body_bank,c.opponent_matchup));
 for(unsigned t=0;t<4096;++t){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;
 u8 b=scenario==0?0:scenario==1?((t%20)==0?PO_INPUT_A|PO_INPUT_UP:0):scenario==2?(u8)rng:(t%12==0?(PO_INPUT_B|PO_INPUT_A):0);
 PO_SetInput(&c,b);PO_Frame(&c,&f);hash=1469598103934665603ULL;
 for(unsigned a=0;a<2048;++a){u8 v=PO_RamRead8(&c,a);add(&v,1);}
 copy=c;copy.bank0_framecmd_vm.stream=0;
 add(&copy.input_now,sizeof(copy)-((char*)&copy.input_now-(char*)&copy));add(&f,sizeof(f));fwrite(&hash,8,1,stdout);
 }}return 0;}
'''
(T/'runner.c').write_text(h)
outs=[]
for name,root in [('original',R/'src'),('packed',packed)]:
 exe=T/(name+'.exe')
 subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_SPI_FIGHT_VM='+('1' if name=='packed' else '0'),'-DPO_DIAGNOSTICS=0',*(['-DPO_COMPLETE_ROSTER=1'] if name=='packed' else []),'-I'+str(T),'-I'+str(root),*[str(root/p.name) for p in sources],str(T/'runner.c'),'-o',str(exe)],check=True)
 result=subprocess.check_output([str(exe)]);outs.append(result)
assert outs[0]==outs[1],next((f'First differing frame {i//8}: match {i//8//16384}' for i in range(len(outs[0])) if outs[0][i]!=outs[1][i]),'different lengths')
report=dict(passed=True,matches=14,scenarios_per_match=4,frames_per_scenario=4096,total_frames=14*4*4096,scope='Packed RAM bytecode vs original full RAM native: every RAM byte, core field and render field; pointers normalized.')
(O/'core-validation.json').write_text(json.dumps(report,indent=2));print(report)
