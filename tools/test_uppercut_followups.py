"""Compare buffered input during the evaded-uppercut return with the NES."""
import argparse,json
import fuzz_fight_states as f
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--observe',action='store_true');args=parser.parse_args()
f.O=f.R/'build/uppercut-followups';f.build();f.validate_reference()
f.PRIMARY.update(script_lock=(0x51,),uppercut_budget=(0x348,),held_direction_latch=(0x6b,),
                dpad=(0xd2,0xd3),punch_polls=(0xd5,0xd7,0xd9))
results=[]
for match in (0,1):
 for when in (70,81):
  for button in (1,4,64,72,136,16):
   entry=bytearray(f.entry_for(match,'stars'));entry[0x348]=match
   buttons=bytearray(128);buttons[:2]=bytes((16,16));buttons[when-1:when+2]=bytes((button,))*3
   r=f.run_case(match,'stars','uppercuts',False,0x53544100,len(buttons),bytes(entry),bytes(buttons),f'followup-{when}-{button}-')
   results.append(r)
   if r['first_difference']:print(json.dumps(dict(case=r['case'],difference=r['first_difference'])),flush=True)
report=dict(passed=all(not r['first_difference'] and not r['reference_unavailable'] for r in results),cases=len(results),
 matching_updates=sum(r['matching_updates'] for r in results),normal_damage_enabled=True,
 first_differences=[dict(case=r['case'],difference=r['first_difference']) for r in results if r['first_difference']],
 source_sha256=f.source_digest(),scope=__doc__.strip())
(f.O/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if not args.observe:assert report['passed'],report['first_differences']
