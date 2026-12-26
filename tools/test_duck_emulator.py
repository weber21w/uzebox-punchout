"""Actual cartridge: double Down retains the native-length duck."""
from playable_probe import *
def press(mask,n=2):
 cmd(f'SET_INPUT 0 {mask} {n}');run(n);cmd('SET_INPUT 0 0 2');run(2)
cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200);press(4)
for _ in range(240):
 if var('po_enabled') and not var('po_loading'):break
 run(10)
else:raise AssertionError(state())
press(8);run(10);press(32);press(32)
assert var('po_action')==3,state()
start=var('po_ticks',2)
for _ in range(40):
 run(1)
 if var('po_action')!=3:break
else:raise AssertionError('duck did not release')
elapsed=(var('po_ticks',2)-start)&65535
assert 20<=elapsed<=26,(elapsed,state())
assert var('po_health')==96,state()
report=dict(passed=True,double_down=True,remaining_updates_after_input=elapsed,health=96)
(O/'duck-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
