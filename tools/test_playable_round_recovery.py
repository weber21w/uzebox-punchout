"""A zero-heart round break must return Mac to normal in the next round."""
from playable_probe import *
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
rf=core+int(re.search(r'\.word\s+(\d+)',(O/'flow-offsets.s').read_text())[1])
def put(a,v):cmd(f'WRITE_MEM SRAM {a&4095} {v}')
def ram(a,v):put(core+(a if a<0x100 else a-0x200),v)
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 2');run(2)
def loaded():
 for _ in range(150):
  if not var('po_loading') and var('po_enabled'):return
  run(20)
 raise AssertionError(state())
try:
 cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200);press(4);loaded();press(8)
 for a in range(0x321,0x325):ram(a,0)
 run(8);assert var('po_mac_color')==134
 # Enter the actual break-screen/resume path with an exhausted fighter.
 for a,v in ((0,3),(3,1),(5,180),(7,1)):put(rf+a,v)
 run(4);loaded();assert var('po_scene')==53,state()
 press(8);loaded();run(12)
 hearts=read(core+0x123,2)
 assert hearts==bytes((2,0)) and var('po_mac_color')==0 and var('po_mac')==0,(list(hearts),state(),var('po_mac_color'))
 report=dict(passed=True,next_round_hearts=20,mac_pose=var('po_mac'),mac_color=var('po_mac_color'))
 (O/'round-recovery-validation.json').write_text(json.dumps(report,indent=2));print(report)
finally:cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
