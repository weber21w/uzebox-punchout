"""Actual cartridge: live input can chain hits in an opponent stun window."""
from playable_probe import *
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
def ram(a,v):cmd(f'WRITE_MEM SRAM {(core+(a if a<256 else a-512))&4095} {v}')
def press(mask,n=4):
 cmd(f'SET_INPUT 0 {mask} {n}');run(n);cmd('SET_INPUT 0 0 2');run(2)
cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200);press(4)
for _ in range(180):
 if var('po_enabled') and not var('po_loading'):break
 run(20)
else:raise AssertionError(state())
press(8);run(10)
# Seed only the opening; punch selection, contacts and recovery run normally.
ram(0x90,0x92);ram(0x4a,24);ram(0x4b,0)
health=var('po_opp_health');hits=[]
for mask in (17,272,17,272):
 press(mask);run(32)
 after=var('po_opp_health');assert after<health,(mask,health,after,state())
 assert not var('po_error') and var('po_phase')==0,state()
 hits.append(dict(buttons=mask,before=health,after=after));health=after
cmd('SCANLINE_PROFILE ENABLE');run(3);rows=[]
for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
cmd('SCANLINE_PROFILE DISABLE');cmd('PAUSE')
report=dict(passed=True,hits=hits,scanline_cycles=1820)
(O/'combo-openers-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
