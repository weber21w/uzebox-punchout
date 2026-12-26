from playable_probe import *
import subprocess,struct
R=O.parents[1]
avr=Path.home()/'AppData/Local/Arduino15/packages/arduino/tools/avr-gcc/7.3.0-atmel3.6.1-arduino7/bin/avr-gcc.exe'
(O/'flow-offsets.c').write_text('#include <stddef.h>\n#include "PunchOutCore.h"\nconst unsigned offsets[]={offsetof(PunchOutCore,round_flow)};\n')
subprocess.run([str(avr),'-mmcu=atmega644','-Os','-DPO_DIAGNOSTICS=0','-DVIDEO_MODE=1','-DPO_PACKED_BYTES=816','-I'+str(O),'-I'+str(R.parents[1]/'kernel'),'-S',str(O/'flow-offsets.c'),'-o',str(O/'flow-offsets.s')],check=True)
offset=int(re.search(r'\.word\s+(\d+)',(O/'flow-offsets.s').read_text())[1]);rf=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))+offset
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 3');run(3)
def loaded():
 for _ in range(100):
  if var('po_enabled') and not var('po_loading') and var('po_scene')<82:return
  run(30)
 raise AssertionError('load timeout')
def put(a,v):cmd(f'WRITE_MEM SRAM {a&4095} {v}')
cmd('PAUSE');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(600);press(4);loaded();press(128);loaded();press(8)
assert var('po_opponent')==1 and var('po_page')==1
for _ in range(60):
 run(30)
 if var('po_phase')==2:break
else:raise AssertionError('Kaiser did not knock Mac down')

# Compare the linked timing lookup to each original captured falling frame.
reference=json.loads((R/'build/fidelity-reference/mac-knockdown.json').read_text())
poses=json.loads((O/'mac-animation.json').read_text())['poses']
address=next(a for n,a in symbols.items() if n=='po_mac_fall' or n.startswith('po_mac_fall.'))
timeline=(O/'Playable.bin').read_bytes()[address:address+45]
for age in range(1,45):
 original=next(p for t,p in reversed(reference['fall_pose_changes']) if t<=age)
 assert poses[timeline[age]]['pose']==original,(age,original,timeline[age])
# Presentation fixtures after a naturally triggered knockdown.
shots=[]
for age in (1,7,10,14,18,26,33,39,44,159,145,135):
 put(rf+6,age);put(rf+4,0);put(rf+5,232);run(3)
 assert var('po_phase')==2
 shots.append(dict(requested_age=age,age=read(rf+6,1)[0],pose=var('po_mac'),y=var('po_mac_y')))
 cmd(f'SCREENSHOT {O/f"mac-down-{age}.png"}')
cmd('SCANLINE_PROFILE ENABLE');run(3)
rows=[]
for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
cmd('SCANLINE_PROFILE DISABLE');cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
(O/'knockdown-presentation.json').write_text(json.dumps(dict(passed=True,nes_fall_frames_checked=44,shots=shots,scanline_cycles=1820),indent=2));print(shots)
