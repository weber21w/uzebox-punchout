"""Cartridge regression: a pending star holds the opponent's finished reaction."""
from playable_probe import *
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
def ram(a,v):cmd(f'WRITE_MEM SRAM {(core+(a if a<256 else a-512))&4095} {v}')
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 2');run(2)
cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200);press(4)
for _ in range(180):
 if var('po_enabled') and not var('po_loading'):break
 run(20)
else:raise AssertionError(state())
press(8);run(10)
for a,v in ((0x90,0x10),(0x91,0x83),(0x341,0),(0x342,1),(0x343,9),(0x344,0x82)):ram(a,v)
# Emulator video frames and logical gameplay updates are separate boundaries.
for _ in range(12):
 run(1)
 if read(core+0x143,1)[0]<9:break
else:raise AssertionError(('star timer did not advance',state()))
assert 0<read(core+0x143,1)[0]<9,state()
assert read(core+0x90,2)==bytes((0x10,0x83)),state()
for _ in range(60):
 run(1)
 if read(core+0x142,1)==bytes((2,)):break
else:raise AssertionError(('star not credited',state()))
assert read(core+0x143,1)==bytes((0,)),state()
assert not var('po_error'),state()
report=dict(passed=True,pending_star_holds_reaction=True,second_star_credited=True,fixture='nine-update star recovery with finished opponent script')
(O/'star-recovery-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
