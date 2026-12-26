"""Cartridge fixture: clock resumes before opponent return completes."""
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
# Seed only the recovery phase; the cartridge advances its own countdown.
ram(0x300,0);ram(0x301,0);ram(5,1);ram(0x306,0);ram(0x307,0)
for offset,value in ((0,1),(5,8),(6,255),(7,1)):put(rf+offset,value)
samples=[];sd=var('po_sd_reads',2)
for _ in range(24):
 run(1)
 timer=read(rf+5,1)[0];active=read(core+0x100,1)[0]
 fraction=tuple(read(core+0x106,2))
 assert var('po_phase')==1,state()
 if timer:assert fraction==(0,0),(timer,fraction)
 samples.append((timer,active,fraction))
assert any(t>0 and not a for t,a,f in samples),samples
assert any(t==0 and a and f!=(0,0) for t,a,f in samples),samples
assert var('po_sd_reads',2)==sd
report=dict(passed=True,clock_ticks_before_opponent_finishes=True,no_sd_reads=True,samples=samples)
(O/'getup-clock-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
