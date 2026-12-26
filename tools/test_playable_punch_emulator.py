"""Live normal punches: correct hand-specific art and fixed raster timing."""
from playable_probe import *

def press(mask):cmd(f'SET_INPUT 0 {mask} 2');run(2);cmd('SET_INPUT 0 0 2');run(2)
def loaded():
 for _ in range(150):
  if not var('po_loading') and var('po_enabled'):return
  run(20)
 raise AssertionError(state())
try:
 cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(600);press(4);loaded();press(8)
 checks=[]
 for mask,required in ((1,{12,23,1,29}),(256,{24,2,30}),(17,{25,13,26,3,31}),(272,{25,27,28,4,32})):
  run(35);cmd(f'SET_INPUT 0 {mask} 4');seen=set()
  for _ in range(29):run(1);seen.add(var('po_mac'))
  assert required<=seen,(mask,seen,required,state())
  assert not var('po_error'),state()
  checks.append(dict(buttons=mask,poses=sorted(seen)))
 press(4);loaded()
 while var('po_opponent')!=3:press(128);loaded()
 press(8);run(10);cmd(f'SCREENSHOT {O/"flamenco-live-fixed.png"}')
 cmd('SCANLINE_PROFILE ENABLE');run(3);rows=[]
 for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
 assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
 cmd('SCANLINE_PROFILE DISABLE')
 report=dict(passed=True,punches=checks,scanline_cycles=1820)
 (O/'punch-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
finally:cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
