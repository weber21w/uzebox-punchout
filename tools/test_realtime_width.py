"""Check original NES side graphics, 240 output pixels and scanout alignment."""
from realtime_probe import *
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
cmd('PAUSE');cmd('VIDEO_BEAM ENABLE');cmd('RASTER_BREAK CLEAR')
cmd('EMU_SET frame_limiter 0')
cmd(f'LOAD_ROM WAIT {ROOT/"default/PUNCHOUT.UZE"}')
for _ in range(600):
 run(1)
 assert not var('po_error')
 if var('po_enabled') and not var('po_loading'):break
else:raise AssertionError('startup timeout')
cmd('SET_INPUT 0 8 2');run(4);cmd('VIDEO_BEAM ENABLE')
op=var('po_opponent')
pal=[rgb_to_uzebox332(NES_RGB[c]) for c in read_fight_profiles(read_ines(ROOT/'assets/punchout.nes').prg)[op].masked]
bg=(OUT/'wide_background.bin').read_bytes();samples=[]
try:
 for y in (0,16,32,48,64,79,80,88,96,160,231):
  cmd(f'RASTER_BREAK SET {y+15} 1750')
  deadline=time.monotonic()+10
  while not cmd('GET_STATE')['paused']:
   assert time.monotonic()<deadline
   time.sleep(.005)
  pixels=cmd('VIDEO_BEAM READ 0 1750')['pixels']
  first,last=383,1702
  assert not any(pixels[:first]) and not any(pixels[last+1:]),('blanking',y)
  if y>=96:assert pixels[first] and pixels[last],('floor edges',y)
  actual=bytes(pixels[first+(x//2)*11+(6 if x&1 else 0)] for x in range(240))
  expected=bytes(pal[bg[y*256+x+8]] if y<224 else pal[0] for x in range(240))
  if y<80:assert actual==expected,('top pixels',y,[(x,a,b) for x,(a,b) in enumerate(zip(actual,expected)) if a!=b][:8])
  else:assert actual[:8]==expected[:8] and actual[-8:]==expected[-8:],('side pixels',y)
  samples.append({'y':y,'first_cycle':first,'last_cycle':last});cmd('RASTER_BREAK CLEAR')
 assert len({p['first_cycle'] for p in samples})==1,samples
 run(2);cmd(f'SCREENSHOT {OUT/"wide-preview.png"}')
 print('PASS: 240 original pixels and aligned 1320-clock scanout:',samples,flush=True)
 p=OUT/'validation.json';report=json.loads(p.read_text());report['output_width']=240;report['beam_samples']=samples;report['original_background_edges']=True;p.write_text(json.dumps(report,indent=2)+'\n')
finally:
 cmd('RASTER_BREAK CLEAR');cmd('VIDEO_BEAM DISABLE')



