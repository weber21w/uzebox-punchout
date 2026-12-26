from pathlib import Path
import subprocess,json
R=Path(__file__).resolve().parents[1];O=R/'default/playable/gameplay-trace';O.mkdir(exist_ok=True)
from test_live_fight_graphics_bridge import write_stubs
if not (O/'avr').exists():write_stubs(O)
src=r'''
#include <stdio.h>
#include <stdlib.h>
#include "PunchOutCore.h"
#include "PunchOutOpponents.h"
static PunchOutCore c;static PunchOutRenderState f;
int main(int argc,char **argv){PO_Init(&c);PO_StartMatch(&c,argc>1?atoi(argv[1]):1);
puts("frame,state,status,stream,pc,selector,render,damage,side,attack,health,active,missing,b0,b1,contact,phase,mac,delay,clock_min,clock_sec,clock_fraction,clock_pause");
for(int i=0;i<(argc>2?6000:1200);++i){PO_SetInput(&c,argc>2 && c.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT ? ((i/3)&1?PO_INPUT_A:PO_INPUT_B):0);PO_Frame(&c,&f);printf("%d,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u\n",i,c.ram[0x90],c.ram[0x91],(c.ram[0x94]|(c.ram[0x95]<<8)),c.bank0_framecmd_vm.pc,c.ram[0xa1],f.fight_graphics_a1,c.ram[0xb5],c.ram[0xb4],!!(c.opponent_event_flags&PO_OPP_FLAG_CAN_HIT_MAC),c.mac_stamina,c.bank0_framecmd_vm.active,c.bank0_framecmd_vm.missing_stream_addr,c.ram[0xb0],c.ram[0xb1],c.ram[0x98],c.round_flow.phase,c.mac_action,c.ram[0x39],c.clock_min,c.clock_sec,((unsigned)c.ram[0x306]<<8)|c.ram[0x307],c.ram[0x301]);}
return 0;}
'''
(O/'trace.c').write_text(src)
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),*[str(p) for p in files],str(O/'trace.c'),'-o',str(O/'trace.exe')],check=True)
import sys
label=sys.argv[1] if len(sys.argv)>1 else 'trace'
for m in ([1] if label=='flow' else range(14)):
 b=subprocess.check_output([str(O/'trace.exe'),str(m)]+(['flow'] if label=='flow' else []));(O/f'{label}-{m}.csv').write_bytes(b)
print(O)


# Integration regression: no idle-frame damage and repeated script completion.
import csv
for m in ([1] if label=='flow' else range(14)):
 rows=list(csv.DictReader((O/f'{label}-{m}.csv').open()))
 assert rows[0]['health']=='96', (m,'damage before a punch')
 assert all(x['missing']=='0' for x in rows),(m,'missing script')
 hits=[x for x,y in zip(rows[1:],rows) if int(x['health'])<int(y['health'])]
 assert all(int(x['damage'])>0 and x['contact']=='3' for x in hits),(m,'damage without script contact')
 if m==1:assert len(hits)>1 and int(hits[0]['frame'])>10,('Kaiser strike/recovery',hits)
if label=='flow':
 getup=next(int(x['frame']) for x,y in zip(rows[1:],rows) if int(x['health'])>int(y['health']))
 assert sum(int(x['frame'])>getup for x in hits)>1,'Opponent stuck after get-up/punch'
print('PASS: script contact and continued recovery',label)

