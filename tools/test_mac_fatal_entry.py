"""Compare naturally reached fatal-hit entries and the next 96 updates with the ROM.

Health and stars are seeded once before fight entry in both copies. Input is
neutral or held Down throughout; no mid-fight memory overrides are used.
"""
import argparse,hashlib,json,subprocess
from pathlib import Path
import fuzz_fight_states as f
from nes_fight_reference import NesFight
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--baseline',type=Path,help='Frozen host build used to identify unchanged pre-contact failures')
args=parser.parse_args()
baseline=None
if args.baseline:
 state=json.loads((args.baseline/'build-state.json').read_text())
 baseline=args.baseline/'mortal.exe'
 assert hashlib.sha256(baseline.read_bytes()).hexdigest()==state['executables_sha256']['mortal.exe']
f.O=f.R/'build/mac-fatal/focused';f.build();f.validate_reference()
fields={**f.PRIMARY,'locks':(0x51,0x91),'clock_flags':(0x300,0x301),'fall_handshake':(5,0xbb),'exhaustion':(0xbc,)}
results=[]
for match in range(14):
 for guard in (False,True):
  entry=bytearray(f.entry_for(match,'one-health'));entry[0x342]=3
  # Profile budget, not the uppercut stress scenario's synthetic refill count.
  entry[0x348]=entry[0x5b2]
  buttons=bytes((4 if guard else 0,))*1200;label=f'm{match:02}-'+('guard' if guard else 'neutral')
  path=f.O/(label+'.entry');path.write_bytes(entry);(f.O/(label+'.inputs')).write_bytes(buttons)
  port=subprocess.check_output([str(f.O/'mortal.exe'),str(match),str(path)],input=buttons)
  nes=NesFight(match,bytes(entry));first=None;fatal=None;retreat=None;script=None;rows=[]
  for tick,mask in enumerate(buttons,1):
   n=nes.frame(mask);p=port[(tick-1)*2048:tick*2048]
   if fatal is None and n[0x391]==0:fatal=tick;script=n[0x50]
   if fatal and retreat is None and n[0x90]==0xc1:retreat=tick
   diff={name:dict(nes=f.value(name,n,aa),port=f.value(name,p,aa)) for name,aa in fields.items() if f.value(name,n,aa)!=f.value(name,p,aa)}
   rows.append(dict(update=tick,nes={f'{a:03x}':n[a] for a in (*f.WATCH,0x51,0x91,0x301)},port={f'{a:03x}':p[a] for a in (*f.WATCH,0x51,0x91,0x301)}))
   if diff:first=dict(update=tick,fields=diff);break
   if fatal and tick==fatal+96:break
  unchanged_precontact=False
  if baseline and first and fatal is None:
   previous=subprocess.check_output([str(baseline),str(match),str(path)],input=buttons)
   unchanged_precontact=previous[:tick*2048]==port[:tick*2048]
  result=dict(case=label,match=match,guard=guard,passed=first is None and fatal is not None,
    unchanged_precontact_failure=unchanged_precontact,
    updates=tick,matching_updates=tick-int(first is not None),fatal_update=fatal,fatal_script=script,
    retreat_update=retreat,first_difference=first,source_sha256=f.source_digest())
  (f.O/(label+'.json')).write_text(json.dumps(dict(**result,recent_updates=rows[-100:]),indent=2)+'\n')
  results.append(result);print(label,fatal,retreat,first,flush=True)
report=dict(passed=all(r['passed'] or r['unchanged_precontact_failure'] for r in results),cases=len(results),
 fatal_cases_passed=sum(r['passed'] for r in results),
 unchanged_precontact_failures=[r['case'] for r in results if r['unchanged_precontact_failure']],
 baseline_source_sha256=state['source_sha256'] if baseline else None,
 matching_updates=sum(r['matching_updates'] for r in results),results=results,source_sha256=f.source_digest(),scope=__doc__.strip())
(f.O/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
assert report['passed'],[(r['case'],r['first_difference']) for r in results if not r['passed']]
