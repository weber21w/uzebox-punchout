"""Exercise Bull's charge and timed counter in the actual AVR cartridge.
The fixture requests the charge directly; full-round host traces cover scheduling.
"""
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
press(4);loaded()
for _ in range(6):press(128);loaded()
press(8);run(4)
cmd(f'WRITE_MEM SRAM {(core+0x90)&4095} 153')
poses=set()
for i in range(1600):
 run(1);poses.add(var('po_pose'))
 assert not var('po_error'),state()
 if read(core+0xBA,1)[0]:break
else:raise AssertionError(('charge never reaches vulnerability',state()))
run(4);cmd(f'SCREENSHOT {O/"bull-charge.png"}')
press(1);run(12)
assert var('po_opp_health')==0,('counter failed',state(),list(read(core+0xB6,5)))
cmd('SCANLINE_PROFILE ENABLE');run(4);rows=[]
for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
cmd('SCANLINE_PROFILE DISABLE')
report=dict(passed=True,fixture='request charge state 0x19',charge_frames=i+1,poses=sorted(poses),timed_body_counter=True,scanline_cycles=1820)
(O/'special-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
