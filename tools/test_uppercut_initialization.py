"""Check bout initialization against the ROM without seeding its response budget."""
import argparse,hashlib,json,struct,subprocess
from pathlib import Path
from capture_bout_intros import capture
from fuzz_fight_reactions import source_digest
from test_live_fight_graphics_bridge import write_stubs

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--observe',action='store_true')
parser.add_argument('--packed',action='store_true',help='Also verify exported match initializers and staged crowd files')
args=parser.parse_args()
R=Path(__file__).resolve().parents[1];O=R/'build/uppercut-initialization';O.mkdir(exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
(O/'test.c').write_text(r'''
#include <stdio.h>
#include <string.h>
#include "PunchOutCore.c"
static PunchOutCore c;
int main(void){
 for(unsigned match=0;match<14;match++){
  memset(&c,0xa5,sizeof c);PO_StartMatch(&c,match);
  printf("%u %u %u\n",match,PO_RamRead8(&c,0x348),PO_RamRead8(&c,0x5B2));
 }
 return 0;
}''')
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(n in p.name for n in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1',
 '-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
rows=[]
for line in subprocess.check_output([str(O/'test.exe')],text=True).splitlines():
 match,budget,profile=map(int,line.split());entry=capture(match)['handoff_ram']
 rows.append(dict(match=match,nes_budget=entry[0x348],port_budget=budget,nes_profile=entry[0x5b2],port_profile=profile,
                  passed=budget==profile==entry[0x348]==entry[0x5b2]))
report=dict(passed=all(r['passed'] for r in rows),cases=len(rows),matches=rows,source_sha256=source_digest(),
            scope='Production PO_StartMatch versus native bout-entry RAM; no response-budget transplant.')
if args.packed:
 for row in rows:
  blob=(R/f'build/match-initializers/init-{row["match"]:02}.bin').read_bytes()
  memory=bytearray((0xa5,))*4096;at=0
  while True:
   address,size=struct.unpack_from('<HB',blob,at);at+=3
   if address==65535:assert size==0 and at==len(blob);break
   memory[address:address+size]=blob[at:at+size];at+=size
  assert memory[0x148]==row['nes_budget'],row
  crowd=R/f'default/training-runtime/CW{row["match"]:02}.DAT';raw=crowd.read_bytes()
  offset=struct.unpack_from('<H',raw,32)[0];assert raw[offset:offset+len(blob)]==blob
  row.update(packed_budget=memory[0x148],crowd_sha256=hashlib.sha256(raw).hexdigest())
 report['packed_cases']=len(rows)
(O/('before.json' if args.observe else 'validation.json')).write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
if not args.observe:assert report['passed']
