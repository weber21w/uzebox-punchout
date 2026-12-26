"""Capture distinct player punches and check their actual cartridge damage."""
from playable_probe import *
cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(600)
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
def press(mask,n=4):
 cmd(f'SET_INPUT 0 {mask} {n}');run(n);cmd('SET_INPUT 0 0 2');run(2)
def loaded():
 for _ in range(30):
  if var('po_enabled') and not var('po_loading'):return
  run(30)
 raise AssertionError('loading')
press(4);loaded() # Select on title opens the opponent preview.
results=[]
for mask,pose,damage in ((1,1,4),(256,2,5),(17,3,5),(272,4,5)):
 loaded();press(8);run(4)
 cmd(f'WRITE_MEM SRAM {(core+0x97)&4095} 1') # Isolate impact art/damage from guard choice.
 cmd(f'SET_INPUT 0 {mask} 2');run(2);cmd('SET_INPUT 0 0 2')
 for _ in range(30):
  if var('po_mac')==pose:break
  run(1)
 else:raise AssertionError(('missing punch',pose,state()))
 assert var('po_opp_health')==96-damage,state()
 run(2) # Present the newly prepared row commands before capturing pixels.
 cmd(f'SCREENSHOT {O/f"player-punch-{pose}.png"}')
 results.append(dict(pose=pose,damage=damage))
 run(60);assert abs(read(core+0xB0,1)[0]-135)<=6 and abs(read(core+0xB1,1)[0]-182)<=6,('anchor drift',state(),list(read(core+0xB0,2)))
 if pose==4:cmd(f'SCREENSHOT {O/"player-neutral.png"}')
 press(4);loaded()
# Inject exhausted HUD digits/meter, then recover through real controller dodges.
press(128);loaded();press(8)
for address,value in ((0x321,0),(0x322,0),(0x323,0),(0x324,0),(0x328,32)):
 cmd(f'WRITE_MEM SRAM {(core+address-0x200)&4095} {value}')
for _ in range(120):
 press(64,4);run(8)
 if read(core+0x123,2)==bytes((2,5)):
  assert read(core+0xBD,1)[0]==4, ("wrong dodge branch",state())
  break
else:raise AssertionError(('dodge recovery',state(),list(read(core+0x123,6))))
cmd('SCANLINE_PROFILE ENABLE');run(4)
rows=[]
for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
cmd('SCANLINE_PROFILE DISABLE')
report=dict(passed=True,punches=results,neutral_anchor=[135,182],exhausted_hearts_restored=25,scanline_cycles=1820)
(O/'player-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report,flush=True)

