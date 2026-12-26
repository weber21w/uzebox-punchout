"""Compare opponent windup state through a saved replay, retaining other mismatches."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from nes_fight_reference import NesFight
from fuzz_fight_states import PRIMARY,value,source_digest
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--case',type=Path,required=True);p.add_argument('--runner',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
c=json.loads(args.case.read_text());B=args.case.resolve().parent;e=(B/c['entry_file']).read_bytes();buttons=(B/c['input_file']).read_bytes()
assert not c['invincible'];assert hashlib.sha256(e).hexdigest()==c['entry_sha256'];assert hashlib.sha256(buttons).hexdigest()==c['input_sha256']
build=json.loads((args.runner.resolve().parent/'build-state.json').read_text());assert build['source_sha256']==source_digest()
port=subprocess.check_output([str(args.runner.resolve()),str(c['match']),str(B/c['entry_file'])],input=buttons)
n=NesFight(c['match'],e);first=None;events=[];previous=e
for t,b in enumerate(buttons,1):
 r=n.frame(b);a=port[(t-1)*2048:t*2048]
 assert a[0x580:0x584]==r[0x580:0x584],(t,list(r[0x580:0x584]),list(a[0x580:0x584]))
 if r[0x581]!=previous[0x581]:events.append(dict(update=t,before=previous[0x581],after=r[0x581],mac_hp=r[0x391],opponent_hp=r[0x398]))
 if first is None:
  ds={k:dict(nes=value(k,r,v),port=value(k,a,v)) for k,v in PRIMARY.items() if value(k,r,v)!=value(k,a,v)}
  if ds:first=dict(update=t,fields=ds)
 previous=r
report=dict(passed=True,updates=len(buttons),tempo_events=events,first_other_gameplay_difference=first,source_sha256=source_digest(),entry_sha256=c['entry_sha256'],input_sha256=c['input_sha256'],scope='Exact $580..$583 comparison on each original-ROM update; later reaction discrepancies are retained, not counted as full gameplay matches.')
args.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
