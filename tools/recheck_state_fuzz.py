"""Recheck a campaign, rerunning the ROM only where a saved prefix changed.

Every old and new host binary receives every full saved input stream. A native
result is reused only when all 2,048 RAM bytes match through its entire sampled
prefix, including the first divergent row. Changed prefixes are rerun against
the ROM. Provenance stays explicit; reused prefixes are not fresh NES runs.
"""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path
import fuzz_fight_states as f

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--before',required=True,type=Path)
parser.add_argument('--output',required=True,type=Path)
parser.add_argument('--accept-legacy-reference',action='store_true',help='Explicitly accept an audited older campaign without reference-code hashes')
parser.add_argument('--resume',action='store_true',help='Reuse completed native cases from an interrupted run with the exact same host, source and inputs')
args=parser.parse_args();old=args.before.resolve().parent;campaign=json.loads(args.before.read_text())
reference_hashes={name:hashlib.sha256((f.R/'tools'/name).read_bytes()).hexdigest()
                  for name in ('nes_fight_reference.py','capture_bout_intros.py','screen_capture.py')}
if 'reference_code_sha256' in campaign:
 assert campaign['reference_code_sha256']==reference_hashes,'Reference changed; run a fresh native campaign'
else:
 assert args.accept_legacy_reference,'Audit the legacy reference first, then pass --accept-legacy-reference'
state=json.loads((old/'build-state.json').read_text())
assert state['source_sha256']==campaign['source_sha256']
assert campaign['rom_sha256']==hashlib.sha256((f.R/'assets/punchout.nes').read_bytes()).hexdigest()
for name,digest in state['executables_sha256'].items():
 assert hashlib.sha256((old/name).read_bytes()).hexdigest()==digest
f.O=args.output.resolve();assert f.O!=old
source=f.source_digest()
if args.resume:
 resume_state=json.loads((f.O/'build-state.json').read_text())
 assert resume_state['source_sha256']==source,'Cannot resume after source edits'
 assert resume_state['tool_sha256']==hashlib.sha256(Path(f.__file__).read_bytes()).hexdigest()
 for name,digest in resume_state['executables_sha256'].items():
  assert hashlib.sha256((f.O/name).read_bytes()).hexdigest()==digest
else:f.build()
start=time.monotonic()
results=[];changed=[];unchanged=[];resumed=[];reference_checked=False
for case in campaign['cases']:
 entry=old/case['entry_file'];buttons=(old/case['input_file']).read_bytes()
 assert hashlib.sha256(entry.read_bytes()).hexdigest()==case['entry_sha256']
 assert hashlib.sha256(buttons).hexdigest()==case['input_sha256']
 exe='invincible.exe' if case['invincible'] else 'mortal.exe'
 before=subprocess.check_output([str(old/exe),str(case['match']),str(entry)],input=buttons)
 after=subprocess.check_output([str(f.O/exe),str(case['match']),str(entry)],input=buttons)
 assert len(before)==len(after)==len(buttons)*2048
 count=case['compared_updates'];end=count*2048
 if not case['reference_unavailable'] and before[:end]==after[:end]:
  result=dict(case);result['source_sha256']=source
  result['verification']=dict(method='full_ram_prefix_equivalence',original_campaign=str(args.before),
      original_source_sha256=campaign['source_sha256'],updates=count,
      prefix_ram_sha256=hashlib.sha256(after[:end]).hexdigest())
  original=json.loads((old/(case['case']+'.json')).read_text())
  (f.O/(case['case']+'.json')).write_text(json.dumps(dict(**result,recent_updates=original['recent_updates']),indent=2)+'\n')
  for name in (case['entry_file'],case['input_file']):shutil.copyfile(old/name,f.O/name)
  unchanged.append(case['case'])
 else:
  cached=None
  if args.resume:
   try:
    candidate=json.loads((f.O/(case['case']+'.json')).read_text())
    keys=('case','match','scenario','profile','invincible','seed','requested_updates','entry_sha256','input_sha256')
    if candidate['source_sha256']==source and all(candidate[k]==case[k] for k in keys):
     if (hashlib.sha256((f.O/case['entry_file']).read_bytes()).hexdigest()==case['entry_sha256'] and
         hashlib.sha256((f.O/case['input_file']).read_bytes()).hexdigest()==case['input_sha256']):
      cached={k:v for k,v in candidate.items() if k!='recent_updates'}
   except (OSError,ValueError,KeyError):pass # A disk-full write may leave an incomplete final case.
  if cached is not None:
   result=cached;result['verification']=dict(method='resumed_original_rom_replay',interrupted_output=str(f.O))
   resumed.append(case['case'])
  else:
   if not reference_checked:f.validate_reference();reference_checked=True
   result=f.run_case(case['match'],case['scenario'],case['profile'],case['invincible'],case['seed'],len(buttons),entry.read_bytes(),buttons)
   result['verification']=dict(method='fresh_original_rom_replay')
   changed.append(case['case']);print(json.dumps(dict(case=case['case'],difference=result['first_difference'])),flush=True)
  assert result['case']==case['case']
 results.append(result)
 (f.O/'progress.json').write_text(json.dumps(dict(completed=len(results),reused_native_prefixes=len(unchanged),fresh_native_replays=len(changed),resumed_native_replays=len(resumed)))+'\n')
assert source==f.source_digest()
coverage={target:dict(nes_cases=sum(target in r['nes_states'] for r in results),port_cases=sum(target in r['port_states'] for r in results),
 matching_prefix_cases=sum(target in r['matching_prefix_states'] for r in results)) for target in f.TARGETS}
report=dict(passed=all(not r['first_difference'] and not r['reference_unavailable'] for r in results),
 case_count=len(results),divergent_cases=sum(bool(r['first_difference']) for r in results),
 inconclusive_cases=sum(bool(r['reference_unavailable']) for r in results),
 compared_updates=sum(r['compared_updates'] for r in results),matching_updates=sum(r['matching_updates'] for r in results),
 coverage=coverage,cases=results,source_sha256=source,rom_sha256=campaign['rom_sha256'],
 seconds=round(time.monotonic()-start,2),scope=__doc__.strip(),
 before=str(args.before),reused_native_prefixes=len(unchanged),fresh_native_replays=len(changed),fresh_native_cases=changed,
 resumed_native_replays=len(resumed),resumed_native_cases=resumed,
 reference_code_sha256=reference_hashes,legacy_reference_explicitly_accepted='reference_code_sha256' not in campaign,
 coverage_scope=campaign['coverage_scope'])
(f.O/'campaign.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('cases','coverage','fresh_native_cases')},indent=2))
