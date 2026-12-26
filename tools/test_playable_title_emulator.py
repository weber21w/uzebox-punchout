"""Title fight choices are visible, unlocked, and do not touch EEPROM."""
from playable_probe import *
raw=(O/'SC0.DAT').read_bytes()
def region(name,a,n):
 return b''.join(bytes(cmd(f'READ_MEM {name} {k} {min(128,a+n-k)}')['values']) for k in range(a,a+n,128))
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 2');run(3)
try:
 cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}')
 before=region('EEPROM',0,2048);run(1200)
 assert var('po_lag_comp')==0
 for lag in range(10):
  assert var('po_lag_comp')==lag
  assert region('SPIRAM',1280+168*80,640)==raw[19968+(14+lag)*640:19968+(15+lag)*640]
  press(16)
 assert var('po_lag_comp')==0
 press(32);assert var('po_lag_comp')==9
 press(16);assert var('po_lag_comp')==0
 press(16);press(16);assert var('po_lag_comp')==2

 for match in range(14):
  assert var('po_scene')==14 and var('po_opponent')==match and not var('po_error'),state()
  assert region('SPIRAM',1280+152*80,640)==raw[19968+match*640:19968+(match+1)*640],match
  press(128)
 assert var('po_opponent')==0
 press(64);assert var('po_opponent')==13
 cmd(f'SCREENSHOT {O/"title-fight-select.png"}')
 press(64);assert var('po_opponent')==12
 press(8)
 for _ in range(50):
  if var("po_scene")==51 and not var("po_loading"):break
  run(30)
 else:raise AssertionError(state())
 press(8)
 for _ in range(50):
  if not var('po_scene') and not var('po_loading') and var('po_page')==1:break
  run(30)
 else:raise AssertionError(state())
 assert var('po_opponent')==12 and not var('po_error'),state()
 assert var('po_lag_comp')==2
 run(120);assert region('EEPROM',0,2048)==before
 assert not any(name in symbols for name in ('WriteEeprom','ReadEeprom','EepromWriteBlock','EepromReadBlock','eeprom_format_table'))
 report=dict(passed=True,visible_choices=14,lag_choices=10,lag_default=0,lag_persists_into_fight=True,wraps_both_directions=True,direct_start=12,eeprom_unchanged=True,eeprom_symbols_absent=True)
 (O/'title-validation.json').write_text(json.dumps(report,indent=2));print(report)
finally:cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
