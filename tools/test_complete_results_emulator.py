"""Live terminal fight states, native result pixels, holds, music and routing.

Terminal states are fixtures: this checks presentation and handoff, not the
referee's decision algorithm or the preceding knockdown/victory animation.
"""
from pathlib import Path
import ast,hashlib,json,re,struct,subprocess,sys,time
from avr_tools import tool
import playable_probe as p
R=Path(__file__).resolve().parents[1];O=p.O;core=p.symbols['core']
names=['round_flow','round','clock_min','clock_sec']
tree=ast.parse((R/'tools/build_playable.py').read_text());node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
flags=eval(compile(ast.Expression(node.value),'flags','eval'),dict(O=O,K=R/'kernel',sys=sys))
(O/'result-offsets.c').write_text('#include <stddef.h>\n#include "PunchOutCore.h"\nconst unsigned offsets[]={'+','.join('offsetof(PunchOutCore,'+n+')' for n in names)+'};\n')
subprocess.run([tool('avr-gcc'),*flags,'-fno-lto','-S',str(O/'result-offsets.c'),'-o',str(O/'result-offsets.s')],check=True)
offsets=dict(zip(names,map(int,re.findall(r'\.word\s+(\d+)',(O/'result-offsets.s').read_text()))))
def put(a,data):
 if isinstance(data,int):data=bytes((data,))
 p.cmd(f'WRITE_MEM SRAM {a&4095} '+' '.join(map(str,data)))
def value(name,n):put(p.symbols[name],n)
def press(mask):p.cmd(f'SET_INPUT 0 {mask} 2');p.run(2);p.cmd('SET_INPUT 0 0 2');p.run(2)
def wait(test,limit=1800):
 for _ in range(limit//5):
  if test():return
  assert not p.var('po_error'),p.state();p.run(5)
 raise AssertionError(('results timeout',p.state(),p.var('po_scene')))
def ready(scene):return p.var('po_scene')==scene and p.var('po_enabled') and not p.var('po_loading')
def spi(a,n):return p.read_region('SPIRAM',a,n)
def patch(raw,screen,slot):
 at=struct.unpack_from('<H',raw,272+slot*2)[0]
 while True:
  dst,n,src=struct.unpack_from('<HBH',raw,at);at+=5
  if not n:return
  screen[dst-1280:dst-1280+n]=raw[src:src+n]
def prompt(raw,screen):
 at=struct.unpack_from('<H',raw,256)[0]+2
 while True:
  dst=struct.unpack_from('<H',raw,at)[0];at+=2
  if dst==65532:return
  n,src=struct.unpack_from('<BH',raw,at);at+=3;screen[dst-1280:dst-1280+n]=raw[src:src+n]
checks=[]
try:
 for command in ('PAUSE','BREAK CLEAR ALL','WATCH CLEAR ALL','RASTER_BREAK CLEAR','EMU_SET frame_limiter 0'):p.cmd(command)
 # KO, TKO, decision win, loss, championship hold, Tyson/ending route, game over.
 for match,result,count,winner,resource,next_scene,losses in ((0,5,10,1,17,40,0),(0,5,3,1,15,40,0),(0,8,0,1,16,40,0),(0,6,10,2,18,39,0),(2,5,3,1,15,19,0),(13,5,3,1,15,27,0),(0,9,0,2,18,26,2)):
  p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.cmd('SET_INPUT 0 0 1');p.run(1200)
  press(4);wait(lambda:ready(0))
  value('po_opponent',match);value('po_losses',losses)
  for name,n in (('round',2),('clock_min',1),('clock_sec',17)):put(core+offsets[name],n)
  put(core+6,2)
  for at,n in ((0x102,1),(0x104,1),(0x105,7),(0x106,48)):put(core+at,n)
  put(core+offsets['round_flow'],bytes((4,result,winner,2,count,0,0,1)))
  wait(lambda:ready(resource));hold=p.var('po_duration')*64
  assert hold==(320 if match in (2,6,12,13) and winner==1 else 64),(match,resource,hold)
  assert p.var('po_wins')==int(winner==1) and p.var('po_losses')==losses+int(winner!=1)
  assert p.var('po_kos')==int(winner==1 and result!=8)
  raw=(O/f'SC{resource-14}.DAT').read_bytes();expected=bytearray(raw[1280:19840]);patch(raw,expected,match)
  if resource not in (16,18):
   for slot in (15,67,87,93):patch(raw,expected,slot) # 1:43.61, round 2
  assert spi(1280,18560)==expected,(match,resource,'initial result pixels')
  assert p.read(p.var('po_scene_palette')*256,768)==raw[512:1280]
  song=7 if resource==18 else 6;audio=(R/f'default/playable/audio-{song}.raw').read_bytes()
  def check_music():
   for _ in range(8):
    if not p.var('busy'):break
    p.run(1)
   fields=p.var('po_audio_fields',2)
   expected=audio[(fields-1)*14:fields*14] if fields*14<=len(audio) else bytes(14)
   assert p.read(p.symbols['state'],14)==expected,(song,fields,'result music discontinuity')
  check_music()
  # An early fresh Start edge is rejected even on the extended title result hold.
  press(8);assert ready(resource)
  p.run(hold);assert ready(resource) and p.var('po_anim',3)==0
  prompt(raw,expected);assert spi(1280,18560)==expected,(match,resource,'prompt pixels')
  reads=p.var('po_sd_reads',2);p.run(20);assert p.var('po_sd_reads',2)==reads
  # Prefix relocation must continue the original song at the same encoded field.
  check_music()
  p.cmd(f'SCREENSHOT {O/f"result-m{match:02}-r{resource}-l{losses}.png"}')
  press(8);wait(lambda:ready(next_scene))
  checks.append(dict(match=match,result=resource,hold=hold,next_scene=next_scene,native_pixels=True,music_continues=True))
  print(checks[-1],flush=True)
 # Exercise the actual round-three countdown and score comparison as well.
 decisions=[]
 for match,score,resource,threshold in ((0,5000,16,(0,0,5,0)),(1,7999,18,(0,0,8,0)),(1,8000,16,(0,0,8,0))):
  p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.cmd('SET_INPUT 0 0 1');p.run(1200)
  value('po_opponent',match);press(4);wait(lambda:ready(0))
  # Stop after the first live update has loaded the opponent's fight profile.
  p.run(10)
  assert p.read(core+0x2F8,4)==bytes(threshold)
  for at in (core+6,core+offsets['round'],core+offsets['round_flow']+3):put(at,3)
  for at in (0x102,0x104,0x105,0x106,0x107):put(core+at,0)
  put(core+0x1E8,bytes(map(int,f'{score:06d}')))
  # No knockdown advantage is required by the original verdict routine.
  put(core+0x1D0,b'\x00\x00')
  wait(lambda:ready(resource))
  assert p.var('po_wins')==int(resource==16) and p.var('po_kos')==0
  decisions.append(dict(match=match,score=score,result=resource))
 report=dict(passed=True,cases=checks,terminal_state_fixtures=True,round_three_decisions=decisions,
  elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
 (O/'complete-results-emulator-validation.json').write_text(json.dumps(report,indent=2)+'\n')
finally:
 for command in ('PAUSE','BREAK CLEAR ALL','SET_INPUT 0 0 1','EMU_SET frame_limiter 1'):p.cmd(command)
