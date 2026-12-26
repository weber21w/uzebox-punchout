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
run(3);assert var('po_audio_track')==2
for _ in range(40):
 press(256);press(1)
 if var('po_phase')==0 and var('po_health')>0:break
assert var('po_phase')==0 and var('po_health')>0,('getup',state())
for _ in range(100):
 run(30)
 if var('po_page')==2:break
else:raise AssertionError('No KO result')
assert read(rf+2,1)[0]==2,('loss winner',state())
loaded();run(3);assert var('po_audio_track')==0
press(8);loaded();assert var('po_scene')==40;press(8);loaded();run(12);assert var('po_page')==1 and var('po_opponent')==1
# Fixtures target UI/round integration; they do not claim a naturally won bout.
put(rf,3);put(rf+3,1);put(rf+5,60);put(rf+7,1);run(12);loaded()
assert var('po_scene')==54,state()
press(8);loaded();run(12)
assert read(rf+3,1)[0]==2 and var('po_phase')==0,('next round',state())
put(rf,4);put(rf+2,1);run(12);loaded();assert var('po_page')==2
assert var('po_audio_track')==0
press(8);loaded();assert var('po_scene')==41;press(8);loaded();run(12);assert var('po_opponent')==2 and var('po_page')==1
assert not var('po_error'),state()
report=dict(passed=True,natural_knockdown=True,controller_getup=True,natural_loss_result=True,retry=True,round_transition_fixture=True,win_advance_fixture=True,music_transitions=True)
(O/'flow-validation.json').write_text(json.dumps(report,indent=2));print(report,flush=True)
