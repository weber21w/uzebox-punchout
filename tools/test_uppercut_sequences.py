"""Exercise zero, last-use and profile-sized uppercut-response budgets."""
import argparse,json
import fuzz_fight_states as f
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--observe',action='store_true');args=parser.parse_args()
f.O=f.R/'build/uppercut-sequences';f.build();f.validate_reference()
f.PRIMARY.update(uppercut_budget=(0x348,),script_lock=(0x51,))
results=[]
for match in (0,1):
 for budget in (0,1,'profile',67):
  entry=bytearray(f.entry_for(match,'stars'));entry[0x348]=entry[0x5b3] if budget=='profile' else budget
  buttons=bytes((16,))*2+bytes(126)
  r=f.run_case(match,'stars','uppercuts',False,0x53544100,len(buttons),bytes(entry),buttons,f'budget-{budget}-')
  results.append(r)
  if r['first_difference']:print(json.dumps(r['first_difference']),flush=True)
report=dict(passed=all(not r['first_difference'] and not r['reference_unavailable'] for r in results),cases=len(results),
 matching_updates=sum(r['matching_updates'] for r in results),normal_damage_enabled=True,
 first_differences=[dict(case=r['case'],difference=r['first_difference']) for r in results if r['first_difference']],
 source_sha256=f.source_digest(),scope=__doc__.strip())
(f.O/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if not args.observe:assert report['passed'],report['first_differences']
