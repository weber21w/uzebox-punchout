"""Cartridge fixture: refill during get-up wait, without unlocking combat."""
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
for a in (0x398,0x399,0x39a):ram(a,0)
ram(0x39e,48);ram(0x300,0);ram(5,1)
for offset,value in ((0,1),(5,28),(6,254),(7,1)):put(rf+offset,value)
samples=[]
for _ in range(15):
 run(1);timer=read(rf+5,1)[0];health=read(core+0x198,1)[0]
 assert health==(0 if timer>19 else 48),(timer,health,state())
 assert var('po_phase')==1 and read(core+0x100,1)[0]==0,state()
 samples.append((timer,health))
assert any(h==0 for t,h in samples) and any(h==48 for t,h in samples),samples
report=dict(passed=True,health=48,combat_locked=True,samples=samples)
(O/'getup-health-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
