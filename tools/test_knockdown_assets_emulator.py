"""Exercise exhaustion, natural Mac fall, and every opponent knockdown overlay."""
from playable_probe import *
import struct,sys
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
rf=core+int(re.search(r'\.word\s+(\d+)',(O/'flow-offsets.s').read_text())[1])
def put(a,v):cmd(f'WRITE_MEM SRAM {a&4095} {v}')
def ram(a,v):put(core+(a if a<0x100 else a-0x200),v)
def named(n,v):put(symbols[n],v)
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 2');run(2)
def loaded():
 for _ in range(150):
  if not var('po_loading') and var('po_enabled'):return
  run(20)
 raise AssertionError(state())
def raster():
 cmd('SCANLINE_PROFILE ENABLE');run(3);rows=[]
 for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
 assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
 cmd('SCANLINE_PROFILE DISABLE')
try:
 cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200);press(4);loaded();press(8)
 for a in range(0x321,0x325):ram(a,0)
 tired=set()
 for _ in range(35):
  run(1);tired.add(var('po_mac'))
 assert {21,22}<=tired and var('po_mac_color')==134,(tired,var('po_mac_color'))
 raster();cmd(f'SCREENSHOT {O/"mac-exhausted.png"}')
 for a,v in ((0x321,2),(0x322,5),(0x323,2),(0x324,5)):ram(a,v)
 run(4);assert var('po_mac_color')==0 and var('po_mac')==0
 # A real opponent strike must drive Mac through visible falling poses.
 press(4);loaded();press(128);loaded();press(8)
 for a in (0x391,0x392,0x393):ram(a,1)
 for _ in range(180):
  run(2)
  if var('po_phase')==2:break
 else:raise AssertionError('No natural Mac knockdown')
 falling=set()
 for _ in range(48):run(1);falling.add(var('po_mac'))
 assert {10,11,14,15,16,17,18,19,20}<=falling,falling
 reports=[]
 for match in (list(map(int,sys.argv[1:])) if len(sys.argv)>1 else list(range(14))):
  press(4);loaded()
  if var('po_scene')==14:press(4);loaded()
  while var('po_opponent')!=match:press(128);loaded()
  press(8)
  before_reads=var("po_sd_reads",2)
  resident=(O/f"PF{match:02}.DAT").read_bytes()[19]
  # Fixture equivalent to first opponent knockdown; freeze combat and start script 2.
  for offset,value in ((0,1),(1,0),(2,0),(4,0),(5,232),(6,0),(7,1),(8,0),(9,1),(10,2),(11,7),(12,48)):put(rf+offset,value)
  if match==4:put(rf+9,8);put(rf+11,10);put(rf+12,0)
  ram(0x90,0x82);ram(5,1);ram(0x300,0);ram(0x3d1,1)
  run(4);loaded();assert var('po_down')==1 and var('po_phase')==1,(match,state())
  seen=set();ys=set();macs=set();raw=(O/f'KD{match:02}.DAT').read_bytes()
  for _ in range(135):
   run(2);seen.add(var('po_pose'));macs.add(var('po_mac'));ys.add(int.from_bytes(read(symbols['po_y'],2),'little',signed=True))
   assert var('po_down') and not var('po_error'),(match,state())
  if resident:assert var('po_sd_reads',2)==before_reads,(match,'unexpected knockdown SD read')
  assert var('po_action')==0 and 33 in macs and any(p>=46 for p in macs),(match,state(),macs)
  assert len(seen)>=2 and min(ys)<-30,(match,seen,ys)
  raster();cmd(f'SCREENSHOT {O/f"opponent-down-{match:02}.png"}')
  # Force the existing count decision, then verify normal fight assets are restored.
  put(rf+4,9 if match==4 else 6);put(rf+5,0);ram(0x39e,48);run(4);loaded();run(4)
  if match==4:
   assert var('po_phase')==5 and not var('po_scene'),(match,state())
   run(90);raster();cmd(f'SCREENSHOT {O/"hippo-ko-announcement.png"}');run(420);loaded();assert var('po_scene') in (15,17),(match,state())
  else:
   assert var('po_phase')==1,(match,'combat resumed before rising')
   rising=set();walk_y=set()
   for _ in range(450):
    rising.add(var('po_pose'));walk_y.add(int.from_bytes(read(symbols['po_y'],2),'little',signed=True));run(2)
    if var('po_phase')==0:break
   else:raise AssertionError((match,'get-up stuck',state(),list(read(rf,14)),list(read(core+0x90,16)),list(read(core+0xb0,16))))
   pf=(O/f'PF{match:02}.DAT').read_bytes()
   assert pf[64+54] in rising,(match,'missing rising art',rising)
   assert len(walk_y)>8 and max(walk_y)>=-2,(match,'missing walk-in',walk_y)
   assert var('po_down')==0 and var('po_phase')==0,(match,state())
  if resident and match!=4:assert var('po_sd_reads',2)==before_reads,(match,'unexpected getup SD read')
  reports.append(dict(match=match,resident_knockdown=bool(resident),poses=sorted(seen),minimum_y=min(ys),restored=match!=4,hippo_counted_out=match==4));print(reports[-1],flush=True)
 report=dict(passed=True,exhausted_poses=sorted(tired),natural_mac_fall_poses=sorted(falling),opponents=reports,scanline_cycles=1820)
 (O/'knockdown-assets-validation.json').write_text(json.dumps(report,indent=2));print('PASS knockdown and exhaustion')
finally:cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
