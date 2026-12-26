"""Verify result loading, clock patches, delayed Start and next-profile routing."""
from playable_probe import *
import struct
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
assert var('po_scene')==17,'Run test_countout_emulator.py first'
def put(a,v):cmd(f'WRITE_MEM SRAM {a&4095} {v}')
def press(mask):cmd(f'SET_INPUT 0 {mask} 2');run(2);cmd('SET_INPUT 0 0 2');run(2)
# Move within the initial hold; a fresh edge must not skip it.
put(symbols['po_age'],8);put(symbols['po_age']+1,0)
press(8);assert var('po_scene')==17,'Start bypassed the native 64-field hold'
run(64);assert var('po_scene')==17
# Prompt stream must stop safely, keeping all dynamic result pixels intact.
if 'po_anim' in symbols:assert var('po_anim',3)==0
raw=(O/'SC3.DAT').read_bytes();expected=bytearray(raw[1280:19840])
remaining=read(core+0x102,1)[0]*60+read(core+0x104,1)[0]*10+read(core+0x105,1)[0]
seconds=180-remaining;sub=min(6,read(core+0x106,1)[0]>>4)
round_number=read(core+6,1)[0]
for slot in (0,14+seconds//60,24+seconds%60,84+sub,91+round_number):
 at=struct.unpack_from('<H',raw,272+slot*2)[0]
 while True:
  to,n,source=struct.unpack_from('<HBH',raw,at);at+=5
  if not n:break
  expected[to-1280:to-1280+n]=raw[source:source+n]
at=struct.unpack_from('<H',raw,256)[0]+2
while True:
 to=struct.unpack_from('<H',raw,at)[0];at+=2
 if to==65532:break
 n,source=struct.unpack_from('<BH',raw,at);at+=3
 expected[to-1280:to-1280+n]=raw[source:source+n]
actual=bytearray()
for at in range(0,len(expected),128):actual+=bytes(cmd(f'READ_MEM SPIRAM {1280+at} {min(128,len(expected)-at)}')['values'])
assert actual==expected,'live result pixels differ from original patches'
before=var('po_sd_reads',2);run(120);assert var('po_sd_reads',2)==before
cmd('SCANLINE_PROFILE ENABLE');run(3);rows=[]
for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
cmd('SCANLINE_PROFILE DISABLE');cmd(f'SCREENSHOT {O/"results-emulator.png"}')
press(8)
for _ in range(200):
 if var('po_scene')==40 and var('po_enabled') and not var('po_loading'):break
 run(20)
else:raise AssertionError(state())
assert var('po_opponent')==1
report=dict(passed=True,result_scene=17,pixels=True,start_hold=64,prompt_terminates=True,next_scene=40,no_sd_while_displayed=True,scanline_cycles=1820)
(O/'results-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
