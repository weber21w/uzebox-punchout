"""Compare uppercut recovery, timer control and fractional clock with the ROM."""
import argparse,json,subprocess
import fuzz_fight_states as f
from nes_fight_reference import NesFight,capture
from fuzz_fight_reactions import value
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--observe',action='store_true');args=parser.parse_args()
f.O=f.R/'build/uppercut-clock';f.build();f.validate_reference()
old=f.R/'build/state-fuzz/uppercut-nonpaired';results=[]
fields={**f.PRIMARY,'script_lock':(0x51,),'uppercut_budget':(0x348,),'clock_control':(0x301,),'clock_fraction':(0x306,0x307)}
def seconds(raw):return raw[0x302]*60+raw[0x304]*10+raw[0x305]
for match in (0,1):
 for budget in (0,1,'profile','repeated'):
  tag=f'm{match:02}-stars-uppercuts-mortal-53544100'
  if budget=='repeated':
   case=json.loads((old/(tag+'.json')).read_text());entry=(old/case['entry_file']).read_bytes();buttons=(old/case['input_file']).read_bytes()
  else:
   entry=bytearray(capture(match)['handoff_ram']);entry[0x342]=3;entry[0x348]=entry[0x5b3] if budget=='profile' else budget
   entry=bytes(entry);buttons=bytes((16,16))+bytes(126)
  label=f'm{match:02}-{budget}';path=f.O/(label+'.entry');path.write_bytes(entry);(f.O/(label+'.inputs')).write_bytes(buttons)
  port=subprocess.check_output([str(f.O/'mortal.exe'),str(match),str(path)],input=buttons)
  native=NesFight(match,entry);history=[];first=None;clock_first=None;paused=[]
  for tick,mask in enumerate(buttons,1):
   n=native.frame(mask);p=port[(tick-1)*2048:tick*2048]
   diff={name:dict(nes=value(name,n,aa),port=value(name,p,aa)) for name,aa in fields.items() if value(name,n,aa)!=value(name,p,aa)}
   if 180-seconds(n)!=seconds(p):diff['remaining_seconds']=dict(nes=180-seconds(n),port=seconds(p))
   history.append(dict(update=tick,nes={f'{a:03x}':n[a] for a in (*f.WATCH,0x301,0x306,0x307)},port={f'{a:03x}':p[a] for a in (*f.WATCH,0x301,0x306,0x307)}))
   if n[0x301]&1:paused.append(tick)
   if diff:first=dict(update=tick,fields=diff);break
  result=dict(case=label,passed=first is None,updates=tick,matching_updates=tick-int(first is not None),first_difference=first,
   paused_updates=paused,source_sha256=f.source_digest(),clock_normalization='NES elapsed seconds converted to the port remaining-seconds representation.')
  (f.O/(label+'.json')).write_text(json.dumps(dict(**result,recent_updates=history[-40:]),indent=2)+'\n');results.append(result)
  print(label,first,flush=True)
report=dict(passed=all(r['passed'] for r in results),cases=len(results),matching_updates=sum(r['matching_updates'] for r in results),
 results=results,source_sha256=f.source_digest(),scope=__doc__.strip())
(f.O/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
if not args.observe:assert report['passed'],[(r['case'],r['first_difference']) for r in results if not r['passed']]
