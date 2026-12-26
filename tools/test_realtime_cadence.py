"""Run immediately after test_realtime_demo.py to check all-profile frame cadence."""
import sys,json
from realtime_probe import *
cmd('EMU_SET frame_limiter 0')
# The integration test leaves the ROM at the beginning of the wrapped Joe scene.
assert var('po_opponent')==0 and var('po_age',2)<5
cadence=[]
for opponent in range(14):
 assert var('po_opponent')==opponent
 age=var('po_age',2);ticks=var('po_ticks',2);run(300)
 assert var('po_age',2)-age==300 and var('po_ticks',2)-ticks==300,(opponent,age,var('po_age',2))
 cadence.append(opponent)
 run(359-var('po_age',2))
 for _ in range(600):
  run(1)
  if var('po_enabled') and not var('po_loading') and var('po_opponent')==(opponent+1)%14 and var('po_age',2)<5:break
 else:raise AssertionError('transition timeout')
 print('300 updates / 300 video frames:',opponent,flush=True)
p=OUT/'validation.json';r=json.loads(p.read_text());r['cadence_profiles']=cadence;r['cadence_updates_per_300_frames']=300;p.write_text(json.dumps(r,indent=2)+'\n')
cmd('EMU_SET frame_limiter 1')
