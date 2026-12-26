"""Recheck saved campaign inputs after an initialization-only change.

Run both frozen old and newly compiled host binaries for every saved input,
comparing every RAM byte through the full requested stream (including beyond
the original first mismatch). Original-ROM results remain in their original
campaign; this report links that evidence to the new source explicitly.
"""
import argparse,hashlib,json,subprocess
from pathlib import Path
import fuzz_fight_states as f

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--campaign',required=True,type=Path)
parser.add_argument('--output',required=True,type=Path)
args=parser.parse_args();old=args.campaign.resolve().parent
campaign=json.loads(args.campaign.read_text());state=json.loads((old/'build-state.json').read_text())
assert state['source_sha256']==campaign['source_sha256']
for name,digest in state['executables_sha256'].items():
 assert hashlib.sha256((old/name).read_bytes()).hexdigest()==digest
f.O=args.output.resolve();assert f.O!=old;f.build()
cases=[]
for case in campaign['cases']:
 entry=old/case['entry_file'];buttons=(old/case['input_file']).read_bytes()
 assert hashlib.sha256(entry.read_bytes()).hexdigest()==case['entry_sha256']
 assert hashlib.sha256(buttons).hexdigest()==case['input_sha256']
 exe='invincible.exe' if case['invincible'] else 'mortal.exe'
 before=subprocess.check_output([str(old/exe),str(case['match']),str(entry)],input=buttons)
 after=subprocess.check_output([str(f.O/exe),str(case['match']),str(entry)],input=buttons)
 assert len(before)==len(after)==len(buttons)*2048
 assert before==after,('Changed replay',case['case'],next(i for i,(a,b) in enumerate(zip(before,after)) if a!=b))
 cases.append(dict(case=case['case'],updates=len(buttons),ram_sha256=hashlib.sha256(after).hexdigest()))
report=dict(passed=True,cases=len(cases),updates=sum(c['updates'] for c in cases),bytes_per_update=2048,
 before_source_sha256=campaign['source_sha256'],source_sha256=f.source_digest(),
 original_rom_campaign=str(args.campaign),scope=__doc__.strip(),replays=cases)
(f.O/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='replays'},indent=2))
