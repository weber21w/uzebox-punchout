"""Replay complete Mac recovery with different mash onset times against the ROM.

Seed the fight once, then compare uninterrupted input streams, including both
script locks, the fall/walk handshake, clock hold and all primary fight fields.
"""
import argparse, hashlib, json, subprocess
from pathlib import Path
import fuzz_fight_states as f
from nes_fight_reference import NesFight
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--baseline',required=True,type=Path)
parser.add_argument('--output',type=Path,default=f.R/'build/mac-standup/sequence')
parser.add_argument('--expect-match',action='store_true',help='Require every complete replay to match, including previously known differences')
args=parser.parse_args();baseline=args.baseline/'mortal.exe'
state=json.loads((args.baseline/'build-state.json').read_text())
assert hashlib.sha256(baseline.read_bytes()).hexdigest()==state['executables_sha256']['mortal.exe']
f.O=args.output;f.build();f.validate_reference()
source=f.source_digest();results=[]
fields={**f.PRIMARY,'locks':(0x51,0x91),'clock_flags':(0x300,0x301),'fall_handshake':(5,0xbb)}
for start in (400,512,520,560):
 entry=f.entry_for(1,'one-health');path=f.O/f'mash-{start}.entry';path.write_bytes(entry)
 buttons=bytes(start)+(bytes((128,128,0,0,64,64,0,0))*100)[:900-start]
 port=subprocess.check_output([str(f.O/'mortal.exe'),'1',str(path)],input=buttons)
 old=subprocess.check_output([str(baseline),'1',str(path)],input=buttons)
 nes=NesFight(1,entry);first=None;old_first=None;restored=None;unlocked=None;unchanged=False
 for tick,mask in enumerate(buttons,1):
  n=nes.frame(mask);p=port[(tick-1)*2048:tick*2048]
  if tick>start and n[0x391] and restored is None:restored=tick
  if restored and unlocked is None and n[0x50]==0x81 and n[0x51]==0x80:unlocked=tick
  diff={k:dict(nes=f.value(k,n,aa),port=f.value(k,p,aa)) for k,aa in fields.items() if f.value(k,n,aa)!=f.value(k,p,aa)}
  old_row=old[(tick-1)*2048:tick*2048]
  old_diff={k:dict(nes=f.value(k,n,aa),port=f.value(k,old_row,aa)) for k,aa in fields.items() if f.value(k,n,aa)!=f.value(k,old_row,aa)}
  if old_diff and old_first is None:old_first=dict(update=tick,fields=old_diff)
  if diff:
   first=dict(update=tick,fields=diff)
   unchanged=restored is None and first==old_first
   break
 result=dict(mash_start=start,passed=first is None,updates=tick,first_difference=first,health_restored=restored,fight_unlocked=unlocked,baseline_first_difference=old_first,unchanged_pre_recovery_difference=unchanged)
 results.append(result);print(result,flush=True)
assert source==f.source_digest(),'Production source changed during test'
report=dict(passed=all(r['passed'] or (not args.expect_match and r['unchanged_pre_recovery_difference']) for r in results),require_complete_match=args.expect_match,results=results,source_sha256=source,scope=__doc__.strip(),baseline=str(args.baseline),baseline_source_sha256=state['source_sha256'])
(f.O/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
assert report['passed']
