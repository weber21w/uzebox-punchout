"""Actual-cartridge checks for Don bait/counter and Hippo recovery/count-out."""
from playable_probe import *
cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(600)
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
def put(a,v):cmd(f'WRITE_MEM SRAM {(core+a if a<256 else core+a-0x200)&4095} {v}')
def press(mask,n=2):
 cmd(f'SET_INPUT 0 {mask} {n}');run(n);cmd('SET_INPUT 0 0 2');run(2)
def loaded():
 for _ in range(40):
  if var('po_enabled') and not var('po_loading'):return
  run(30)
 raise AssertionError(state())
press(4);loaded()
for _ in range(3):press(128);loaded()
press(8);press(272);run(350)
assert var('po_health')<96 and var('po_opp_health')==96,('Don counter',state())
print('Don blocked and counterattacked',flush=True)
press(4);loaded();press(128);loaded();press(8)
def open_belly():
 for _ in range(65):
  press(272);run(24)
  if read(core+0x4A,1)[0] and read(core+0xB8,2)==bytes(2):return
 raise AssertionError(('Hippo opening not found',state(),list(read(core+0x90,16))))
open_belly();health=[]
for _ in range(15):press(1);run(18);health.append(var('po_opp_health'))
assert 84<=min(health)<96 and health[-1]>0,health
assert read(core+0x4A,1)[0]==0,('opening never closed',health)
print('Hippo bounded opening',health,flush=True)
# Start a fresh Hippo bout with three health to exercise a real last body hit.
press(4);loaded();press(8)
for a in (0x398,0x399,0x39A):put(a,3)
open_belly()
for _ in range(8):
 press(1);run(18)
 if var('po_opp_health')==0:break
assert var('po_opp_health')==0,state()
for _ in range(20):
 run(45)
 if var('po_scene')==17:break
 assert var('po_page')==1 and var('po_opp_health')==0,('Hippo got up',state())
loaded();assert var('po_scene')==17,('Hippo did not lose',state())
report=dict(passed=True,don_block_counter=True,hippo_opening_health=health,hippo_first_down_count_out=True)
(O/'recovery-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report,flush=True)
