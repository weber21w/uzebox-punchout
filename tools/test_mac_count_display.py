from pathlib import Path
import sys,json,hashlib
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'tools'))
from playable_probe import *
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
def ram(a,v):cmd(f'WRITE_MEM SRAM {(core+(a if a<256 else a-512))&4095} {v}')
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 2');run(2)
try:
 cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0')
 cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200);press(4);run(60);press(128);run(60);press(8)
 for a in (0x391,0x392,0x393):ram(a,1)
 for _ in range(300):
  run(2)
  if var('po_phase')==2:break
 else:raise AssertionError(state())
 reads=var('po_sd_reads',2);poses=set();flashes=set();shot=False
 art=(O/'effects.bin').read_bytes()[22096-12288:22352-12288]
 # White mask from the supplied NES ROM's count-3 screen (149 lit pixels).
 assert hashlib.sha256(art).hexdigest()=='4bbfe034b55e2fa5823d6f7518c38f7df967c470e6c8878977c745abc5357082'
 live=b''.join(bytes(cmd(f'READ_MEM SPIRAM {a} 128')['values']) for a in (22096,22224))
 assert live==art, 'GET UP resident data differs from the package'
 cmd('SCANLINE_PROFILE ENABLE');cmd('SCANLINE_PROFILE CLEAR')
 for field in range(350):
  run(1);pose=var('po_mac');poses.add(pose)
  assert var('po_phase')==2 and not var('po_error'),state()
  if field>220:
   row=read(512+(216-81)*6,3)
   shown=int.from_bytes(row[:2],'little')==22096
   flashes.add(shown)
   if shown and pose>=70 and not shot:cmd(f'SCREENSHOT {O/"mac-count-get-up.png"}');shot=True
 assert {46,50,60,67,69,70,71}<=poses,poses
 assert flashes=={False,True} and shot
 assert var('po_sd_reads',2)==reads
 rows=[]
 for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
 assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
 for n in range(300):
  cmd(f'SET_INPUT 0 {128 if n&1 else 0} 2');run(2)
  if var('po_phase')==0:break
 else:raise AssertionError(('getup failed',state()))
 assert var('po_health')>0 and var('po_sd_reads',2)==reads
 report=dict(passed=True,referee_and_count_poses=sorted(poses),get_up_flashes=True,get_up=True,sd_reads=0,scanline_cycles=1820)
 (O/'mac-count-display-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
finally:
 cmd('SET_INPUT 0 0 1');cmd('PAUSE');cmd('SCANLINE_PROFILE DISABLE');cmd('EMU_SET frame_limiter 1')
