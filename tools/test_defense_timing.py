"""Replay qualified defense inputs against the original Mac scripts.

Checks state, script lock, guard-release mode and input history on every
update. Incoming damage is disabled in both test copies; production is intact.
"""
import argparse,json
from pathlib import Path
import fuzz_fight_states as f

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--observe',action='store_true',help='Save all differences without requiring a pass')
args=parser.parse_args();f.O=f.R/'build/defense-timing';f.build();f.validate_reference()
f.PRIMARY={'mac_script':(0x50,),'script_lock':(0x51,),'guard_mode':(0x6a,),
 'incoming_defenses':(0x76,0x77),'dpad':(0xd2,0xd3),'punch_polls':(0xd5,0xd7,0xd9)}
cases=[]
def add(name,parts,scenario='fresh',frames=80):
 buttons=b''.join(bytes((b,))*n for b,n in parts)
 assert len(buttons)<=frames
 buttons+=bytes(frames-len(buttons))
 cases.append((name,scenario,buttons))
for direction in (1,2):
 for hold in (2,3,10,40):add(f'dodge-{direction}-hold-{hold}',[(direction,hold)])
 for release in (1,2,3,5):
  add(f'dodge-{direction}-release-{release}',[(direction,2),(0,release),(3-direction,2)])
 for onset in (14,16,18,20,22):
  for button in (3-direction,8):
   add(f'dodge-{direction}-cancel-{button}-{onset}',[(direction,2),(0,onset-3),(button,2)])
 add(f'dodge-{direction}-tired',[(direction,2)],'exhausted',45)
 # The ROM is the oracle for direct diagonals and imperfect button order.
 # Down-first may select guard; do not encode an invented dodge grace window.
 for diagonal in (direction|4,direction|8):
  for hold in (1,2,10,40):add(f'diagonal-{diagonal}-hold-{hold}',[(diagonal,hold)])
 for skew in (1,2,3,6,12):
  add(f'down-first-{direction}-{skew}',[(4,skew),(direction|4,12)])
  add(f'side-first-{direction}-{skew}',[(direction,skew),(direction|4,12)])
 for release in (1,2,3,4):
  add(f'guard-diagonal-{direction}-release-{release}',[(4,3),(0,release),(direction|4,12)])
 for skew in (0,2,6):
  add(f'tired-diagonal-{direction}-{skew}',[(4,skew),(direction|4,12)],'exhausted')
for hold in (2,3,14,15,16,20,40):add(f'guard-hold-{hold}',[(4,hold)])
for release in (1,2,3,4,5,8,12):add(f'guard-duck-release-{release}',[(4,2),(0,release),(4,2)])
for other in (1,2,8,72,136):add(f'guard-change-{other}',[(4,2),(other,20)])
for button in (64,128,16):add(f'guard-punch-{button}',[(4,5),(4|button,8),(button,8)])
results=[]
for name,scenario,buttons in cases:
 result=f.run_case(0,scenario,'defense',True,0x53544100,len(buttons),buttons=buttons,prefix=name+'-')
 results.append(result)
 if result['first_difference']:print(name,json.dumps(result['first_difference']),flush=True)
report=dict(passed=all(not r['first_difference'] and not r['reference_unavailable'] for r in results),
 cases=len(results),matching_updates=sum(r['matching_updates'] for r in results),
 first_differences=[dict(case=r['case'],difference=r['first_difference']) for r in results if r['first_difference']],
 source_sha256=f.source_digest(),scope=__doc__.strip())
(f.O/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='first_differences'},indent=2))
if not args.observe:assert report['passed'],report['first_differences'][:3]
