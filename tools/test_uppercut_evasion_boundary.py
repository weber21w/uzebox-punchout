"""Controlled contact probes for $80 versus paired $81/$FF uppercut evasions.

Both test copies replace the defense byte exactly once at star contact. No
production hook is added. These are boundary probes, not natural-input TAS runs.
"""
import argparse,hashlib,json,subprocess
import fuzz_fight_states as f
from nes_fight_reference import NesFight
from screen_capture import prg

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--observe',action='store_true');args=parser.parse_args()
f.O=f.R/'build/uppercut-nonpaired'/('before' if args.observe else 'after')
f.build();f.validate_reference()
core=f.O/'Core.c';needle='static void FightHitRules(PunchOutCore *po)\n{'
core.write_text(core.read_text().replace(needle,needle+'''
    if(po->mac_action==PO_MAC_STAR_PUNCH && !po->mac_punch_connected && MacPunchIsActive(po)){
        PO_RamWrite8(po,0xB6,forced_defense);++forced_contacts;
    }
''',1))
runner=f.O/'replay.c';source=runner.read_text().replace('#include "Core.c"','static unsigned char forced_defense;static unsigned forced_contacts;\n#include "Core.c"')
source=source.replace('PO_Init(&c);','forced_defense=e[2047];PO_Init(&c);')
source=source.replace('return 0;\n}', 'assert(forced_contacts==1);return 0;\n}')
runner.write_text(source)
files=[p for p in (f.R/'src').glob('PunchOut*.c') if not any(n in p.name for n in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1',
 '-DSTATE_FUZZ_INVINCIBLE=0','-I'+str(f.O),'-I'+str(f.R/'src'),*map(str,files),str(runner),'-o',str(f.O/'mortal.exe')],check=True)
state=json.loads((f.O/'build-state.json').read_text())
state.update(controlled_contact_defense=True,harness_sha256=hashlib.sha256(runner.read_bytes()+core.read_bytes()).hexdigest())
state['executables_sha256']['mortal.exe']=hashlib.sha256((f.O/'mortal.exe').read_bytes()).hexdigest()
(f.O/'build-state.json').write_text(json.dumps(state,indent=2)+'\n')
instances=[]
class BoundaryFight(NesFight):
 def __init__(self,match,snapshot,invincible=False):
  super().__init__(match,snapshot,invincible);self.contacts=[];original=self.cpu.step
  def step():
   if self.cpu.pc==0x8259 and self.m[0x8259:0x8260]==prg[7*8192+0x259:7*8192+0x260] and self.m[0x74]&128:
    self.m[0xb6]=snapshot[2047];self.contacts.append(self.m.frame)
   original()
  self.cpu.step=step;instances.append(self)
f.NesFight=BoundaryFight
f.PRIMARY.update(script_lock=(0x51,),uppercut_budget=(0x348,))
if not args.observe:f.PRIMARY.update(opponent_defenses=(0xb6,0xb7,0xb8,0xb9))
results=[]
for match in (0,1):
 for defense in (128,129,255):
  for when in ((0,) if args.observe else (0,70,81)):
   entry=bytearray(f.entry_for(match,'stars'));entry[0x348]=match;entry[2047]=defense
   buttons=bytearray(128);buttons[:2]=bytes((16,16))
   if when:buttons[when-1:when+2]=bytes((72,))*3
   result=f.run_case(match,'stars','uppercuts',False,0x53544100,128,bytes(entry),bytes(buttons),f'def-{defense}-followup-{when}-')
   assert len(instances[-1].contacts)==1,instances[-1].contacts
   results.append(result);print(result['case'],result['first_difference'],flush=True)
report=dict(passed=all(not r['first_difference'] and not r['reference_unavailable'] for r in results),
 cases=len(results),matching_updates=sum(r['matching_updates'] for r in results),source_sha256=f.source_digest(),
 controlled_contact_defense=True,production_damage_enabled=True,
 first_differences=[dict(case=r['case'],difference=r['first_difference']) for r in results if r['first_difference']],scope=__doc__.strip())
(f.O/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if not args.observe:assert report['passed'],report['first_differences']
