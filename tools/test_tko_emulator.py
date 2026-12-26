"""Third knockdown must visibly celebrate before results, with resident SFX/PCM."""
from playable_probe import *
import re,struct,sys
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
rf=core+int(re.search(r'\.word\s+(\d+)',(O/'flow-offsets.s').read_text())[1])
def put(a,v):cmd(f'WRITE_MEM SRAM {a&4095} {v}')
def ram(a,v):put(core+(a if a<256 else a-512),v)
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 2');run(2)
def loaded():
 for _ in range(180):
  if not var('po_loading') and var('po_enabled'):return
  run(20)
 raise AssertionError(state())
def raster():
 cmd('SCANLINE_PROFILE ENABLE');run(3);rows=[]
 for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
 assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows),[(r['row'],r['line_cycles']) for r in rows if r['line_cycles']!=1820]
 cmd('SCANLINE_PROFILE DISABLE')
cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200);press(4);loaded()
reports=[]
for match in (list(map(int,sys.argv[1:])) if len(sys.argv)>1 else range(14)):
 while var('po_opponent')!=match:press(128);loaded()
 press(8);before=var('po_sd_reads',2)
 for offset,value in ((0,1),(1,0),(2,0),(4,0),(5,232),(6,0),(7,1),(8,0),(9,3),(10,2),(11,1),(12,0)):put(rf+offset,value)
 ram(0x90,0x82);ram(5,1);ram(0x300,0);ram(0x3d1,3)
 run(220);assert var('po_phase')==1 and not var('po_scene'),state()
 run(20);assert var('po_phase')==5 and not var('po_scene'),state()
 observed=[];previous_pcm=None
 for n in (30,30,30,30,120,160,75):
  run(n);assert not var('po_scene') and var('po_phase')==5,state()
  age=read(rf+6,1)[0]+read(rf+5,1)[0]*256
  pcm=var('crowd_position',2)
  if previous_pcm is not None and n==30:
   advanced=(pcm-previous_pcm)%1472;assert 900<=advanced<=1065,(match,'crowd stream underrun',advanced)
  previous_pcm=pcm
  observed.append((age,var('po_mac'),var('po_audio_track'),var('po_audio_crowd')))
  assert var('po_sd_reads',2)==before,(match,'celebration performed SD read')
  if 50<age<90:cmd(f'SCREENSHOT {O/f"tko-announcement-{match:02}.png"}')
  if 100<age<200:
   raster();cmd(f'SCREENSHOT {O/f"tko-victory-{match:02}.png"}')
 assert any(v[1] in (80,81) for v in observed),observed
 for _ in range(180):
  run(10)
  if var('po_scene')==15 and not var('po_loading') and var('po_enabled'):break
 else:raise AssertionError((match,state()))
 reports.append(dict(match=match,samples=observed,no_sd_during_celebration=True));print(reports[-1],flush=True)
 press(4);run(300);press(4);loaded()
heap=symbols['__heap_start'];gap=b''.join(read(a,min(128,0x1100-a)) for a in range(heap,0x1100,128));untouched=next((i for i,b in enumerate(gap) if b!=0xA5),len(gap))
assert untouched>=80,untouched
(O/'tko-validation.json').write_text(json.dumps(dict(passed=True,matches=reports,scanline_cycles=1820,minimum_stack_gap=untouched),indent=2));print('PASS TKO',untouched)
