"""Isolated landed-hit star counter plus a live Hippo guard in the cartridge."""
from playable_probe import *
cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(600)
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
def press(mask,n=2):
 cmd(f'SET_INPUT 0 {mask} {n}');run(n);cmd('SET_INPUT 0 0 2');run(2)
def loaded():
 for _ in range(40):
  if var('po_enabled') and not var('po_loading'):return
  run(30)
 raise AssertionError(state())
press(4);loaded();press(8);run(4)
for punch in range(20):
 cmd(f'WRITE_MEM SRAM {(core+0x97)&4095} 1') # Isolate rewards from guard probabilities.
 press(1);run(28)
 for _ in range(100):
  if read(core+0x90,1)[0] in (1,129):break
  run(2)
 else:raise AssertionError(('reaction did not finish',state()))
 assert read(core+0x142,1)[0]==(1 if punch==19 else 0),(punch,state(),list(read(core+0x142,6)))
assert var('po_opp_health')==16,state()
press(8);assert read(core+0x142,1)[0]==0,state()
# Leave before the star punch knocks Joe down, select Hippo.
press(4);loaded()
for _ in range(4):press(128);loaded()
assert var('po_opponent')==4,state()
press(8);run(4);press(272)
seen=False;poses=set()
for _ in range(22):
 run(1)
 if read(core+0x90,1)[0]&127==5:
  seen=True;poses.add(var('po_pose'))
assert seen and var('po_opp_health')==96 and read(core+0x123,2)==bytes((1,9)),(state(),seen)
assert read(core+0x142,1)[0]==0
cmd('SCANLINE_PROFILE ENABLE');run(4);rows=[]
for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
cmd('SCANLINE_PROFILE DISABLE');assert not var('po_error')
report=dict(passed=True,joe_first_star_hit=20,star_spent=True,hippo_block=True,block_poses=sorted(poses),scanline_cycles=1820)
(O/'reward-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
