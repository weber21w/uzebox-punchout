"""Check row 80 before scanout, including clipped and opposite-hand poses."""
import os,sys,time,struct,json,hashlib
from pathlib import Path
sys.path.insert(0,'tools');os.environ.setdefault('PUNCHOUT_PROBE_DIR',str(Path('default/training-runtime').resolve()))
import playable_probe as p
from pose_avr_test_cpu import load
from build_crowd_assets import descriptors
from packed_fight_pixels import pixels
_,sym=load(p.O/'Playable.elf');results=[]
def put(name,value,size=1):p.cmd(f'WRITE_MEM SRAM {p.symbols[name]&4095} '+' '.join(map(str,(value&((1<<(size*8))-1)).to_bytes(size,'little'))))
def until(pc):
 p.cmd(f'RUN_TO {pc//2}');end=time.monotonic()+60
 while not p.cmd('GET_STATE')['paused']:
  assert time.monotonic()<end,'breakpoint timeout';time.sleep(.005)
try:
 for match in (0,2,6,11):
  for c in ('PAUSE','BREAK CLEAR ALL','WATCH CLEAR ALL','EMU_SET frame_limiter 0'):p.cmd(c)
  p.cmd(f'LOAD_ROM WAIT {p.O/"PUNCHOUT.UZE"}');p.run(1200);put('po_opponent',match);p.cmd('SET_INPUT 0 4 4');p.run(4);p.cmd('SET_INPUT 0 0 2');p.run(200)
  assert not p.var('po_error') and not p.var('po_scene')
  pf=(p.O/f'PF{match:02}.DAT').read_bytes();h=pf[12];d=struct.unpack_from('<I',pf,32)[0]-32768;sd=p.var('po_sd_reads',2)
  cases=[(0,48,0),(pf[64+42],48,0),(0,79,struct.unpack_from('b',pf,16)[0]),(0,80,0),(0,81,0),(0,80-h,0)]
  for pose,top,x in cases:
   assert pose<pf[10];put('po_pause',0);until(sym['prepare']);put('po_pose',pose);put('po_x',x);put('po_y',top-pf[14]-pf[13],2)
   until(sym['po_crowd_frame_done']);put('po_pause',1)
   for _ in range(200):
    until(sym['po_body_hsync']);regs=p.cmd('READ_REGS')
    rr=regs.get('regs',regs.get('registers'))
    if rr is None:raise AssertionError(regs)
    if rr[10]==80:break
    # RUN_TO resumes past the current breakpoint automatically.
   else:raise AssertionError('first body line not reached')
   expected=bytearray([pf[48]])*224;y=80-top
   if 0<=y<h:
    a,n=struct.unpack_from('<HH',pf,320+pose*4);lo,hi,f=descriptors(pf[d+a:d+a+n],h)[y];at=lo+hi*256+((f>>7)<<16);left=(f&127)+x+16
    assert 0<=left<=160;(expected.__setitem__(slice(left,left+64),pixels(pf,at)))
   actual=p.read(p.symbols['po_lines'],224)
   assert actual==expected,(match,pose,top,x,[(i,a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b][:12])
   assert p.var('po_sd_reads',2)==sd
   results.append(dict(match=match,pose=pose,top=top,x=x,pixels=224));print(results[-1],flush=True)
  p.cmd('SCANLINE_PROFILE ENABLE');p.run(3);rows=[];first=p.var('first_render_line')-1;count=p.var('render_lines_count')+1
  for y in range(first,first+count,16):rows+=p.cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,first+count-y)}')['rows']
  assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows),[(r['row'],r['line_cycles']) for r in rows if not r['valid'] or r['line_cycles']!=1820]
  p.cmd('SCANLINE_PROFILE DISABLE')
 report=dict(passed=True,cases=results,scanline_cycles=1820,no_fight_sd_reads=True,elf_sha256=hashlib.sha256((p.O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((p.O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
 (p.O/'crowd-bridge-validation.json').write_text(json.dumps(report,indent=2))
finally:
 for c in ('PAUSE','BREAK CLEAR ALL','SCANLINE_PROFILE DISABLE','EMU_SET frame_limiter 1'):p.cmd(c)
