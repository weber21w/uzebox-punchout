"""Cartridge fixture: post-knockdown pattern selection."""
from playable_probe import *
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
rf=core+int(re.search(r'\.word\s+(\d+)',(O/'flow-offsets.s').read_text())[1])
def put(a,v):cmd(f'WRITE_MEM SRAM {a&4095} {v}')
def ram(a,v):put(core+(a if a<256 else a-512),v)
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 2');run(2)
cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200);press(4)
for _ in range(180):
 if var('po_enabled') and not var('po_loading'):break
 run(20)
else:raise AssertionError(state())
press(8);run(10)
# Seed a completed recovery; the cartridge must choose the post-KD set.
expected=read(core+0x232,2) # logical $0502/$0503: set 1 stream pointer
ram(0x90,0);ram(0x91,0x83);ram(0x36,0);ram(0x37,0)
for offset,value in ((0,1),(5,0),(6,255),(7,1)):put(rf+offset,value)
for _ in range(30):
 run(1)
 if read(rf,1)==bytes((0,)) and read(core+0x35,1)==bytes((1,)):break
else:raise AssertionError((state(),list(read(rf,8)),list(read(core+0x35,8))))
assert var('po_phase')==0,state()
assert read(core+0x35,1)==bytes((1,)),read(core+0x35,3)
assert read(core+0x3b,2)==expected,(read(core+0x3b,2),expected)
report=dict(passed=True,action_set=1,stream_pointer=int.from_bytes(expected,'little'),fixture='completed opponent get-up')
(O/'getup-pattern-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
