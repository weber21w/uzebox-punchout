"""Replay head/body recovery and simultaneous inputs against original gameplay.

Incoming hits are suppressed in both copies to isolate input/recovery paths.
The production cartridge retains normal damage; mortal replay is separate.
"""
import argparse,json
import fuzz_fight_states as f
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--observe',action='store_true');args=parser.parse_args()
f.O=f.R/'build/input-handoff';f.build();f.validate_reference()
f.PRIMARY.update(held_direction_latch=(0x6b,),script_lock=(0x51,),guard_mode=(0x6a,),
 incoming_defenses=(0x76,0x77),dpad=(0xd2,0xd3),punch_polls=(0xd5,0xd7,0xd9))
cases=[]
for match in (0,1):
 for punch in (64,128,72,136):
  for direction in (1,2,4,8):
   cases.append((f'punch-{punch}-held-{direction}',match,'fresh',bytes((punch,))*3+bytes((direction,))*117))
for button in (64,128):
 for direction in (1,2,4,8):
  cases.append((f'head-followup-{button}-{direction}',0,'fresh',bytes((136,))*3+bytes((button|direction,))*60+bytes(57)))
for scenario in ('fresh','stars','exhausted'):
 for direction in (1,2,4,8):
  cases.append((f'start-direction-{direction}',0,scenario,bytes((16|direction,))*60+bytes(60)))
results=[]
for name,match,scenario,buttons in cases:
 r=f.run_case(match,scenario,'mixed',True,0x53544100,len(buttons),buttons=buttons,prefix=name+'-')
 results.append(r)
 if r['first_difference']:print(name,json.dumps(r['first_difference']),flush=True)
report=dict(passed=all(not r['first_difference'] and not r['reference_unavailable'] for r in results),
 cases=len(results),matching_updates=sum(r['matching_updates'] for r in results),
 first_differences=[dict(case=r['case'],difference=r['first_difference']) for r in results if r['first_difference']],
 source_sha256=f.source_digest(),scope=__doc__.strip())
(f.O/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='first_differences'},indent=2))
if not args.observe:assert report['passed'],report['first_differences'][:3]
