"""Third knockdown must visibly celebrate before results, with resident SFX/PCM."""
from playable_probe import *
import re,struct,sys
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
rf=core+int(re.search(r'\.word\s+(\d+)',(O/'flow-offsets.s').read_text())[1])
def put(a,v):cmd(f'WRITE_MEM SRAM {a&4095} {v}')
def ram(a,v):put(core+(a if a<256 else a-512),v)
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 2');run(2)
def loaded():
 for _ in range(180):
  if not var('po_loading') and var('po_enabled'):return
  run(20)
 raise AssertionError(state())
def raster():
 cmd('SCANLINE_PROFILE ENABLE');run(3);rows=[]
 for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
 assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows),[(r['row'],r['line_cycles']) for r in rows if r['line_cycles']!=1820]
 cmd('SCANLINE_PROFILE DISABLE')
cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200);press(4);loaded()

press(8);before=var('po_sd_reads',2)
# Start at count ten's final gesture, retaining the native count-out rule.
for offset,value in ((0,1),(1,0),(2,0),(4,10),(5,3),(6,252),(7,1),(8,0),(9,8),(10,2),(11,10),(12,0)):put(rf+offset,value)
ram(0x50,0x41);ram(0x90,0x8d);ram(0x91,0x81);ram(5,1);ram(0x300,0)
run(8);assert var('po_phase')==5,state()
# The forced fixture skips fatal-punch recovery; seed its completed script
# after the in-flight fight update has settled into victory.
ram(0x50,0x41);ram(0x51,0x81)
observed=[]
for n in (10,30,30,20,30,50,100):
 run(n);assert var('po_phase')==5 and not var('po_scene'),state()
 age=read(rf+6,1)[0]+read(rf+5,1)[0]*256
 observed.append((age,var('po_mac')))
 if 70<=age<96:
  assert var('po_mac')==33,observed
  raster();cmd(f'SCREENSHOT {O/"countout-ko-call.png"}')
 assert var('po_sd_reads',2)==before
assert any(p==33 for a,p in observed),observed
assert any(p in (80,81) for a,p in observed),observed
# Exercise the rest of the victory, including its loop-counter pause.
for target in (294,295,296,304,368,470):
 age=read(rf+6,1)[0]+read(rf+5,1)[0]*256
 if age<target:run(target-age)
 age=read(rf+6,1)[0]+read(rf+5,1)[0]*256
 assert var('po_phase')==5 and not var('po_scene'),state()
 observed.append((age,var('po_mac')))
 assert var('po_sd_reads',2)==before
raster()
for _ in range(180):
 run(10)
 if var('po_scene')==17 and not var('po_loading') and var('po_enabled'):break
else:raise AssertionError(state())
assert read(core+0x50,1)[0]==0x41,'Victory script overwritten at results'
(O/'countout-validation.json').write_text(json.dumps(dict(passed=True,samples=observed,no_sd_during_celebration=True,scanline_cycles=1820,results_scene=17,victory_script_retained=True),indent=2));print('PASS COUNT OUT',observed)

