"""Natural Mac knockdown: opponent cancels its strike while scanout stays stable."""
import sys,json
from pathlib import Path
R=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R/'tools'))
from playable_probe import *
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
def ram(a,v):cmd(f'WRITE_MEM SRAM {(core+(a if a<256 else a-512))&4095} {v}')
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 2');run(2)
try:
 cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0')
 cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200);press(4);run(60);press(128);run(60);press(8)
 for a in (0x391,0x392,0x393):ram(a,1)
 for _ in range(300):
  run(2)
  if var('po_phase')==2:break
 else:raise AssertionError(('no natural knockdown',state()))
 reads=var('po_sd_reads',2);poses=set();falling=set()
 # The hit is reported on the fight tick that starts the count. Allow the
 # next 30-Hz logic tick to consume the idle request, retaining fall poses.
 for _ in range(4):run(1);falling.add(var('po_mac'))
 cmd('SCANLINE_PROFILE ENABLE');cmd('SCANLINE_PROFILE CLEAR')
 for _ in range(100):
  run(1)
  assert var('po_phase')==2,state()
  assert read(core+0x90,1)[0]&127==1,(state(),read(core+0x90,12).hex())
  assert not var('po_error')
  poses.add(var('po_pose'));falling.add(var('po_mac'))
 assert var('po_sd_reads',2)==reads
 assert len(poses)>1,('opponent idle frozen',poses)
 assert {10,11,14,15,16,17,18,19,20}<=falling,falling
 for step in range(300):
  cmd(f'SET_INPUT 0 {128 if step&1 else 0} 2');run(2)
  if var('po_phase')==0:break
  assert var('po_phase')==2,state()
  assert read(core+0x90,1)[0]&127==1
 else:raise AssertionError(('Mac did not get up',state()))
 cmd('SET_INPUT 0 0 1')
 assert var('po_health')>0 and var('po_sd_reads',2)==reads
 rows=[]
 for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
 assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
 report=dict(passed=True,opponent_idle_poses=sorted(poses),mac_fall_poses=sorted(falling),mac_getup=True,sd_reads=0,scanline_cycles=1820)
 (O/'count-idle-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
finally:
 cmd('PAUSE');cmd('SCANLINE_PROFILE DISABLE');cmd('EMU_SET frame_limiter 1')
