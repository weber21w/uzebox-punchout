"""Compare real guard contacts and nonfatal recoil with the original ROM.

Entry health/hearts/stars are set once in both copies. No invulnerability,
healing or mid-fight resynchronization is used. Fatal-hit entry is separate.
"""
import argparse,json
from pathlib import Path
import fuzz_fight_states as f

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--observe',action='store_true')
args=parser.parse_args();f.O=f.R/'build/block-recovery';f.build();f.validate_reference()
old_value=f.value
def value(name,row,addresses):
 if name=='paired_wait':return [int((row[0x91]&0xfe)==0x82)]
 return old_value(name,row,addresses)
f.value=value
f.PRIMARY.update(script_lock=(0x51,),paired_wait=(0x91,),incoming_defenses=(0x76,0x77),
 guard_mode=(0x6a,),contact=(0x98,0xbd),last_punch=(0x3d2,),dpad=(0xd2,0xd3),punch_polls=(0xd5,0xd7,0xd9))
results=[]
def run(name,match,buttons,hearts=None,stars=0):
 entry=bytearray(f.entry_for(match,'fresh'))
 if hearts is not None:
  entry[0x321:0x325]=bytes((hearts//10,hearts%10,hearts//10,hearts%10));entry[0xbc]=bool(hearts)
  if not hearts:entry[0x50]=0x82;entry[0x328]=32;entry[0x36]=4
 entry[0x342]=stars;entry[0x34a]=0x40+stars # HUD glyph; preserve the real response budget at $348.
 result=f.run_case(match,'fresh','hold-guard',False,0x53544100,len(buttons),bytes(entry),buttons,name+'-')
 results.append(result)
 if result['first_difference']:print(name,json.dumps(result['first_difference']),flush=True)
for match,contact in ((1,95),(2,116),(5,163),(6,40),(7,242),(8,46),(9,31),(10,51),(11,88)):
 run(f'roster-{match}',match,bytes((4,))*(contact+32))
for hearts in (0,1,2,3,20):
 for stars in (0,3):run(f'hearts-{hearts}-stars-{stars}',1,bytes((4,))*140,hearts,stars)
# Put the first contact on the guard's last frame, then test queued inputs
# throughout recoil and its paired handoff instead of injecting a reaction.
run('guard-exit-contact',1,bytes(78)+bytes((4,))*2+bytes(60))
for button in (1,2,4,64,128,72,136,192):
 run(f'recoil-input-{button}',1,bytes((4,))*95+bytes((button,))*25+bytes(20))
report=dict(passed=all(not r['first_difference'] and not r['reference_unavailable'] for r in results),
 cases=len(results),matching_updates=sum(r['matching_updates'] for r in results),
 first_differences=[dict(case=r['case'],difference=r['first_difference']) for r in results if r['first_difference']],
 source_sha256=f.source_digest(),normal_damage_enabled=True,scope=__doc__.strip())
(f.O/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='first_differences'},indent=2))
if not args.observe:assert report['passed'],report['first_differences'][:3]
