"""Exercise all automatic ending fades/pages and preserve music and live record."""
from pathlib import Path
import hashlib,json,struct,time
from capture_ending import capture
import playable_probe as p
R=Path(__file__).resolve().parents[1];O=p.O
def put(name,data):
 if isinstance(data,int):data=bytes((data,))
 p.cmd(f'WRITE_MEM SRAM {p.symbols[name]&4095} '+' '.join(map(str,data)))
def press(mask):p.cmd(f'SET_INPUT 0 {mask} 2');p.run(2);p.cmd('SET_INPUT 0 0 2');p.run(2)
def ready(scene):return p.var('po_scene')==scene and p.var('po_enabled') and not p.var('po_loading')
def wait(test):
 for _ in range(400):
  if test():return
  assert not p.var('po_error'),p.state();p.run(5)
 raise AssertionError(('ending timeout',p.state(),p.var('po_scene')))
def spi(a,n):return p.read_region('SPIRAM',a,n)
def until(label):
 p.cmd('STEP_INTO');p.cmd(f'RUN_TO {p.symbols[label]//2}');deadline=time.monotonic()+45
 while not p.cmd('GET_STATE')['paused']:
  assert time.monotonic()<deadline,('ending marker timeout',label);time.sleep(.005)
checks=[];native=capture()
try:
 for command in ('PAUSE','BREAK CLEAR ALL','WATCH CLEAR ALL','RASTER_BREAK CLEAR','EMU_SET frame_limiter 0'):p.cmd(command)
 p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.cmd('SET_INPUT 0 0 1');p.run(1200)
 put('po_wins',12);put('po_losses',2);put('po_kos',11);put('po_next',27);press(8);wait(lambda:ready(27))
 previous_audio=0
 for i,card in enumerate(native['cards']):
  resource=27+i;wait(lambda:ready(resource));reads=p.var('po_sd_reads',2)
  p.run(80)
  full_palette=p.read(p.var('po_scene_palette')*256,768);full_pixels=spi(1280,18560)
  full_actual=bytes(full_palette[c*256+v] for v in full_pixels for c in range(3))
  full_expected=next(frame[2] for frame in reversed(card['frames']) if frame[0]-card['start']<=p.var('po_age',2))
  record_pixels={y*240+x for y in range(160,168) for a in (75,84,102,111,129,138) for x in range(a,a+9)} if i==11 else set()
  assert all(a==b for n,(a,b) in enumerate(zip(full_actual,full_expected)) if n not in record_pixels),(resource,'full-color ending pixels')
  if i<11:until('scene_start')
  else:p.run(card['end']-card['start']+20)
  assert ready(resource) and p.var('po_sd_reads',2)==reads
  assert p.var('po_age',2)>=card['end']-card['start']
  if i<11:assert p.var('po_age',2)<=card['end']-card['start']+2
  else:assert p.var('po_anim',3)==0
  palette=p.read(p.var('po_scene_palette')*256,768);pixels=spi(1280,18560)
  actual=bytes(palette[c*256+v] for v in pixels for c in range(3));expected=card['frames'][-1][2]
  ignored={y*240+x for y in range(160,168) for a in (75,84,102,111,129,138) for x in range(a,a+9)} if i==11 else set()
  assert all(a==b for n,(a,b) in enumerate(zip(actual,expected)) if n not in ignored),(resource,'native ending pixels')
  fields=p.var('po_audio_fields',2);assert fields>previous_audio,(resource,'music restarted')
  previous_audio=fields
  if i==11:
   raw=(O/'SC24.DAT').read_bytes();y=raw[13];assert y==160
   for j,digit in enumerate((1,2,0,2,1,1)):
    x=raw[14]+j//2*9+(j&1)*3
    for row in range(8):assert pixels[(y+row)*80+x:(y+row)*80+x+3]==raw[16+digit*24+row*3:19+digit*24+row*3]
   p.cmd(f'SCREENSHOT {O/"ending-final.png"}')
  checks.append(dict(resource=resource,hold=card['end']-card['start'],music_field=fields,native_full_color_pixels=True,native_final_pixels=True,no_sd_during_page=True))
  print(checks[-1],flush=True)
  if i<11:p.cmd('STEP_INTO');p.run(5)
 press(8);wait(lambda:ready(14))
 report=dict(passed=True,pages=checks,live_record=True,final_start_returns_title=True,
  elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
 (O/'ending-emulator-validation.json').write_text(json.dumps(report,indent=2)+'\n')
finally:
 for command in ('PAUSE','BREAK CLEAR ALL','SET_INPUT 0 0 1','EMU_SET frame_limiter 1'):p.cmd(command)
