"""Capture Sandman’s shipping round-two handoff from a private CUEX API instance."""
from pathlib import Path
import argparse
import hashlib
import json
import time
import ast
import re
import subprocess
import sys
import playable_probe as p
from avr_tools import tool
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('out', type=Path)
parser.add_argument('--trace-updates', type=int, default=0)
parser.add_argument('--trace-core-state', action='store_true')
parser.add_argument('--trace-hud', action='store_true')
parser.add_argument('--stop-after-first-switch', action='store_true')
parser.add_argument('--stop-at-pose-index', type=int)
parser.add_argument('--whole-bout', action='store_true',help='trace neutral play to fight-over; report an incomplete run if the update limit is reached')
parser.add_argument('--entry-state',type=Path,help='align the core once at the pre-update handoff boundary')
parser.add_argument('--input-script',type=Path,help='physical pad masks, applied at logical update boundaries')
parser.add_argument('--screenshot-tick',type=int,help='save a completed display image during a scripted trace')
args = parser.parse_args()
out = args.out
out.mkdir(parents=True, exist_ok=True)
from fight_input_script import read_script,apply_event
input_events=read_script(args.input_script) if args.input_script else []
if input_events:
 assert input_events[0]['tick']>=11,'Keep the initial handoff/request checks neutral'
 (out/'input-script.json').write_text(json.dumps(input_events,indent=2)+'\n')
phase_offset=None
if args.whole_bout:
 root=Path(__file__).resolve().parents[1]
 tree=ast.parse((root/'tools/build_playable.py').read_text())
 node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
 flags=eval(compile(ast.Expression(node.value),'AVR layout flags','eval'),dict(O=p.O,K=root/'kernel',sys=sys))
 flags=[f for f in flags if f!='-flto']
 layout=out/'core-layout.s'
 source='#include <stddef.h>\n#include "PunchOutCore.h"\nvoid layout(void){__asm__(".set capture_round_flow,%c0"::"n"(offsetof(PunchOutCore,round_flow)));}\n'
 subprocess.run([tool('avr-gcc'),*flags,'-I'+str(root/'src'),'-S','-x','c','-o',str(layout),'-'],input=source,text=True,check=True)
 phase_offset=int(re.search(r'\.set capture_round_flow,(\d+)',layout.read_text())[1])
def put(a,v):p.cmd(f'WRITE_MEM SRAM {a&4095} {v}')
def signed_var(name,size=1):
 value=p.var(name,size)
 return value-(1<<(size*8)) if value&(1<<(size*8-1)) else value
def press(mask):
 p.cmd(f'SET_INPUT 0 {mask} 4');p.run(4);p.cmd('SET_INPUT 0 0 2');p.run(2)
def wait(condition):
 for _ in range(300):
  if condition():return
  p.run(5)
 raise RuntimeError(p.state())
p.cmd('LOAD_ROM WAIT '+str(p.O/'PUNCHOUT.UZE'))
p.run(1200)
put(p.symbols['po_opponent'],11);press(4)
wait(lambda:p.var('po_enabled') and not p.var('po_scene'))
core=p.symbols['core']
for a,v in ((0x391,63),(0x392,63),(0x393,63),(0x398,41),(0x399,41),(0x39a,41),(0x342,2),
            (0x302,0),(0x304,0),(0x305,0),(0x306,0),(0x307,0)):
 put(core+a-512,v)
wait(lambda:p.var('po_enabled') and p.var('po_scene')==64)
press(8)
frame = next(name for name in p.symbols if name.startswith('PO_Frame.constprop.'))
def until(name):
 p.cmd(f'RUN_TO {p.symbols[name]//2}')
 deadline = time.monotonic()+30
 while not p.cmd('GET_STATE')['paused']:
  assert time.monotonic()<deadline, name
  time.sleep(.03)
 assert p.cmd('READ_REGS')['pc'] & 65535 == p.symbols[name]//2
until(frame)
assert p.var('po_buffered') and not p.var('po_enabled')
# This fixture includes the changes made by load_opponent and scene_start
# immediately before they call the regular fight update.
size = 0x494
if args.entry_state:
 entry=args.entry_state.read_bytes()
 assert len(entry)==size
 for at in range(0,size,64):
  data=entry[at:at+64]
  p.cmd(f'WRITE_MEM SRAM {(core+at)&4095} '+' '.join(map(str,data)))
(out/'pre-update.bin').write_bytes(p.read(core,size))
until('po_round_clock_restored')
(out/'post-update.bin').write_bytes(p.read(core,size))
until('po_round_handoff_ready')
ring=p.var('po_ring_base',2)+65536
crowd=p.read(p.symbols['po_storage']+536,2)
crowd=int.from_bytes(crowd,'little')
(out/'ring.bin').write_bytes(p.read_region('SPIRAM',ring,7168))
(out/'crowd.bin').write_bytes(p.read_region('SPIRAM',196608+crowd,2560))
(out/'commands.bin').write_bytes(p.read_region('SRAM',512,912))
lookup=p.var('po_ring_palette')*256
(out/'top-palette.bin').write_bytes(p.read_region('SRAM',lookup+64,192)
                                  +p.read_region('SRAM',lookup-192,192)
                                  +p.read_region('SRAM',320,192))
(out/'palette-shadow.bin').write_bytes(p.read(p.symbols['po_storage']+552,42))
(out/'state.json').write_text(json.dumps({n:p.var(n,s) for n,s in [('po_pose',1),('po_mac',1),('po_x',1),('po_y',2),('po_mac_x',1),('po_mac_y',1),('po_mac_color',1),('po_ticks',2),('po_age',2),('po_ring_palette',1)]},indent=2))
print((out/'state.json').read_text())
p.cmd('EMU_SET system_messages 0')
# Hold the published frame while the emulator assembles its screenshot.
put(p.symbols['po_pause'],1)
p.run(3)
assert not p.var('po_ticks',2)
p.cmd(f'SCREENSHOT {out.resolve()/"fight-opening.bmp"}')
if args.trace_updates:
 put(p.symbols['po_pause'],0)
 p.cmd('SET_INPUT 0 0 1')
 start = p.var('vsync_counter',2)
 rows = []
 states = bytearray()
 hud_frames = bytearray()
 opening_pose = p.var('po_pose')
 first_switch = None
 bout_over=False
 previous_core_field=start
 pacing=[]
 for tick in range(1,args.trace_updates+1):
  apply_event(p,input_events,tick)
  until('po_round_update_complete')
  assert p.var('po_ticks',2)==tick
  core_field=p.var('vsync_counter',2)
  raw=p.read(core,size)
  pacing.append(dict(tick=tick,field=(core_field-start)&65535,
                     delta=(core_field-previous_core_field)&65535))
  previous_core_field=core_field
  if args.trace_core_state:
   states.extend(raw)
  if args.whole_bout:
   bout_over=raw[phase_offset]==4
   if bout_over:
    rows.append(dict(tick=tick,field=(core_field-start)&65535,pose=None,mac=None,fight_over=True))
    break
  until('po_crowd_published')
  if args.trace_hud:
   hud_frames.extend(p.read_region('SPIRAM',ring,1280))
  field = (p.var('vsync_counter',2)-start)&65535
  pose = p.var('po_pose')
  rows.append(dict(tick=tick,field=field,pose=pose,mac=p.var('po_mac'),
                   x=signed_var('po_x'),
                   top=signed_var('po_y',2),core_field=(core_field-start)&65535))
  if input_events:
   rows[-1].update(mac_x=signed_var('po_mac_x'),mac_y=signed_var('po_mac_y'),mac_color=p.var('po_mac_color'))
  if tick==args.screenshot_tick:p.cmd(f'SCREENSHOT {out.resolve()/"punch-reaction.bmp"}')
  if ((args.stop_after_first_switch and pose != opening_pose) or
      pose == args.stop_at_pose_index):
   until('po_body_pixels_done')
   first_switch = dict(tick=tick,pose=pose,published_field=field,
                       scan_field=(p.var('vsync_counter',2)-start)&65535)
   break
 (out/'pose-trace.json').write_text(json.dumps(rows,indent=2)+'\n')
 if args.trace_core_state:
  (out/'core-trace.bin').write_bytes(states)
 if args.trace_hud:
  (out/'hud-trace.bin').write_bytes(hud_frames)
 if first_switch is not None:
  (out/'first-pose-switch.json').write_text(json.dumps(first_switch,indent=2)+'\n')
 if args.whole_bout:
  report=dict(scope=('Scripted defensive inputs' if input_events else 'Neutral play')+' through Sandman round-two fight-over in the 256-KiB shipping runtime',
              complete_bout=bout_over,updates=len(rows),phase_offset=phase_offset,
              update_field_deltas={str(d):sum(r['delta']==d for r in pacing) for d in sorted({r['delta'] for r in pacing})},
              missed_display_fields=p.var('po_missed',2),cartridge_sha256=hashlib.sha256((p.O/'PUNCHOUT.UZE').read_bytes()).hexdigest(),
              rows=pacing)
  (out/'bout-pacing.json').write_text(json.dumps(report,indent=2)+'\n')
  print(json.dumps({k:v for k,v in report.items() if k!='rows'}),flush=True)
