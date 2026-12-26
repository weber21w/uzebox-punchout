"""Compare get-up button polling and refill onset against the original ROM.

One-health entry is seeded once. Inputs are applied without resynchronization.
These bounded checks stop before the still-incomplete standing-up handoff.
"""
import json,subprocess
import fuzz_fight_states as f
from nes_fight_reference import NesFight
f.O=f.R/'build/mac-getup/input';f.build();f.validate_reference()
source=f.source_digest()
fields={**f.PRIMARY,'locks':(0x51,0x91),'clock_flags':(0x300,0x301),'fall_handshake':(5,0xbb)}
patterns={
 'two-poll-alternating':(bytes((128,128,0,0,64,64,0,0))*8)[:57],
 'single-poll-taps':(bytes((128,0,64,0))*22)[:88],
 'held-left':bytes((128,))*88,
 'held-right':bytes((64,))*88,
 'held-both':bytes((192,))*88,
 'one-release-poll':(bytes((128,128,0))*30)[:88],
 'two-poll-both':(bytes((192,192,0,0))*15)[:57],
}
results=[]
for name,tail in patterns.items():
 entry=f.entry_for(1,'one-health');buttons=bytes(512)+tail
 path=f.O/(name+'.entry');path.write_bytes(entry)
 port=subprocess.check_output([str(f.O/'mortal.exe'),'1',str(path)],input=buttons)
 nes=NesFight(1,entry);first=None;native_refill=None;port_refill=None
 for tick,mask in enumerate(buttons,1):
  n=nes.frame(mask);p=port[(tick-1)*2048:tick*2048]
  if tick>512 and any(f.value('hearts',n,f.PRIMARY['hearts'])) and native_refill is None:native_refill=tick
  if tick>512 and any(f.value('hearts',p,f.PRIMARY['hearts'])) and port_refill is None:port_refill=tick
  diff={k:dict(nes=f.value(k,n,aa),port=f.value(k,p,aa)) for k,aa in fields.items() if f.value(k,n,aa)!=f.value(k,p,aa)}
  if diff:first=dict(update=tick,fields=diff);break
 result=dict(case=name,passed=first is None,updates=tick,first_difference=first,native_refill_update=native_refill,port_refill_update=port_refill)
 results.append(result);print(result,flush=True)
assert source==f.source_digest(),'Production source changed during the test'
report=dict(passed=all(r['passed'] for r in results),results=results,source_sha256=source,scope=__doc__.strip())
(f.O/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
assert report['passed']
