"""Exercise added Mac poses in the actual cartridge; fixture hit/down actions."""
from playable_probe import *
import subprocess
avr=Path.home()/'AppData/Local/Arduino15/packages/arduino/tools/avr-gcc/7.3.0-atmel3.6.1-arduino7/bin/avr-gcc.exe'
(O/'animation-offsets.c').write_text('#include <stddef.h>\n#include "PunchOutCore.h"\nconst unsigned offsets[]={offsetof(PunchOutCore,mac_vm)};\n')
subprocess.run([str(avr),'-mmcu=atmega644','-Os','-DPO_DIAGNOSTICS=0','-DVIDEO_MODE=1','-DPO_PACKED_BYTES=816','-I'+str(O),'-I'+str(O.parents[3]/'kernel'),'-S',str(O/'animation-offsets.c'),'-o',str(O/'animation-offsets.s')],check=True)
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
vm=core+int(re.search(r'\.word\s+(\d+)',(O/'animation-offsets.s').read_text())[1])
def put(a,v):cmd(f'WRITE_MEM SRAM {a&4095} {v}')
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 2');run(2)
def loaded():
 for _ in range(40):
  if var('po_enabled') and not var('po_loading'):return
  run(30)
 raise AssertionError(state())
cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(600);press(4);loaded();press(8)
seen=set()
for mask,pose in ((64,5),(128,6),(32,7)):
 run(30);press(mask);assert var('po_mac')==pose,(pose,state());seen.add(pose)
 cmd(f'SCREENSHOT {O/f"mac-animation-{pose}.png"}')
for action,timer,pose in ((10,24,8),(10,12,9),(5,19,12),(6,19,13)):
 put(vm,action);put(vm+1,timer);run(4);assert var('po_mac')==pose,(pose,state());seen.add(pose)
 cmd(f'SCREENSHOT {O/f"mac-animation-{pose}.png"}')
put(vm,11);put(vm+1,80)
for _ in range(16):
 run(2);pose=var('po_mac');assert pose in (10,11),state();seen.add(pose)
 if pose==10:cmd(f'SCREENSHOT {O/"mac-animation-10.png"}')
assert {5,6,7,8,9,10,11,12,13}<=seen
cmd('SCANLINE_PROFILE ENABLE');run(4);rows=[]
for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
cmd('SCANLINE_PROFILE DISABLE');assert not var('po_error')
report=dict(passed=True,new_mac_poses=sorted(seen),scanline_cycles=1820)
(O/'animation-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
