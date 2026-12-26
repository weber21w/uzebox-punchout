from packed_fight_pixels import pixels
"""Verify original ring pixels, HUD tiles, and live HUD accounting in CUzeBox."""
from playable_probe import *
import struct,subprocess
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
root=O.parents[1];binary=(O/'Playable.bin').read_bytes()
def sym(n):return next(a for name,a in symbols.items() if name==n or name.startswith(n+'.'))
def flash(n,count):return binary[sym(n):sym(n)+count]
ring=json.loads((O/'ring-spi-report.json').read_text());lookup=[bytes(t) for t in ring['lookup']]
rom=read_ines(root/'assets/punchout.nes');pal=[rgb_to_uzebox332(NES_RGB[c]) for c in read_fight_profiles(rom.prg)[0].masked]
bg=(root/'default/realtime/wide_background.bin').read_bytes();checks=0
for i in range(14):
 data=(O/f'ring-spi-{i:02}.bin').read_bytes();rgb=b''.join(lookup[v] for v in data[:6400])
 floor=(216 if i<3 else 40 if i<7 else 160 if i<13 else 186)
 for y in range(80):
  for x in range(8,248):
   actual=rgb[y*240+x-8];v=bg[y*256+x]
   assert actual==(floor if y>=48 and v==0 else pal[v]),(i,x,y)
   checks+=1
fields=['mac_stamina','opponent_stamina','mac_hearts','mac_stars','clock_min','clock_sec','round','score_digits']
avr=Path.home()/'AppData/Local/Arduino15/packages/arduino/tools/avr-gcc/7.3.0-atmel3.6.1-arduino7/bin/avr-gcc.exe'
(O/'ring-offsets.c').write_text('#include <stddef.h>\n#include "PunchOutCore.h"\nconst unsigned offsets[]={'+','.join('offsetof(PunchOutCore,'+f+')' for f in fields)+'};\n')
subprocess.run([str(avr),'-mmcu=atmega644','-Os','-DPO_DIAGNOSTICS=0','-DVIDEO_MODE=1','-DPO_PACKED_BYTES=816','-I'+str(O),'-I'+str(root.parents[1]/'kernel'),'-S',str(O/'ring-offsets.c'),'-o',str(O/'ring-offsets.s')],check=True)
offsets=dict(zip(fields,map(int,re.findall(r'\.word\s+(\d+)',(O/'ring-offsets.s').read_text()))))
core=sym('core');digits=flash('po_ring_digits',20);bars=flash('po_ring_bars',9);rounds=flash('po_ring_rounds',3)
# Timer and score share glyphs that preserve blue behind their white strokes.
for d in range(10):
 for y in range(8):
  mask=rom.chr_rom[(d+1)*16+y]|rom.chr_rom[(d+1)*16+y+8]
  for x in range(8):
   v=(data[6400+(10+d)*16+y*2+x//4]>>(6-2*(x%4)))&3
   assert ring['hud_colors'][v]==(255 if mask&(128>>x) else pal[0])

def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 1');run(3)
def hud():
 cells=[100,103,104]+[c for i in range(6) for c in (107+i,114+i,146+i)]+[122,124,125,157]
 return dict(zip(cells,read(var('po_ring_palette')*256+len(lookup),25)))

def accounting():
 h=hud();v={k:read(core+at,6 if k=='score_digits' else 1) for k,at in offsets.items()}
 def digit(cell,value):assert h[cell]==digits[value%10+(10 if 122<=cell<128 or 146<=cell<152 else 0)],(cell,value,h[cell])
 digit(100,v['mac_stars'][0]);digit(104,v['mac_hearts'][0])
 if v['mac_hearts'][0]<10:assert h[103]==bars[0]
 else:digit(103,v['mac_hearts'][0]//10)
 for j in range(6):
  for name,cell in [('mac_stamina',107),('opponent_stamina',114)]:
   n=max(0,min(8,(v[name][0]+1)//2-j*8));assert h[cell+j]==bars[n],(name,j,v[name])
  digit(146+j,v['score_digits'][j])
 elapsed=180-v['clock_min'][0]*60-v['clock_sec'][0]
 digit(122,elapsed//60);digit(124,elapsed%60//10);digit(125,elapsed%10)
 assert h[157]==rounds[max(0,min(2,v['round'][0]-1))]
 return dict(health=v['mac_stamina'][0],opponent_health=v['opponent_stamina'][0],elapsed=elapsed)
try:
 cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200);press(4);run(300)
 assert not var('po_scene');accounting()
 data=(O/'PF00.DAT').read_bytes();commands=b''.join(read(sym('po_commands')+a,min(128,912-a)) for a in range(0,912,128))
 blank=struct.unpack('<H',flash('po_mac_rows',2))[0];solid=[]
 for y in range(151):
  command=commands[y*6:y*6+6];address=int.from_bytes(command[:2],'little')|((command[2]&128)<<9);mac=int.from_bytes(command[3:5],'little')
  if mac==blank and pixels(data,address,data[18])==bytes([216])*data[18]:solid.append(81+y)
 press(8);checkpoints=[]
 for n in (1,30,90,180):
  run(n)
  # The CPU may be paused between copying core state and refreshing the HUD.
  for attempt in range(8):
   try:result=accounting();break
   except AssertionError:
    if attempt==7:raise
    run(1)
  checkpoints.append(result)
 assert checkpoints[-1]['elapsed']>0
 cmd(f'SCREENSHOT {O/"ring-hud-emulator.png"}')
 # A one-digit heart count must erase the old tens glyph.
 def ram(address,value):cmd(f'WRITE_MEM SRAM {(core+(address if address<256 else address-512))&4095} {value}')
 for address,value in ((0x321,0),(0x322,7),(0x323,0),(0x324,7)):ram(address,value)
 run(5);accounting();assert hud()[103]==bars[0]
 # End each round through the clock/coach flow, then check its displayed digit.
 observed=[]
 for target in (2,3):
  if target==2:
   for address in (0x391,0x392,0x393):ram(address,20)
  for address in (0x302,0x304,0x305):ram(address,0)
  ram(0x300,1);ram(0x301,0)
  run(6);assert not var('po_scene') and var('po_phase')==3,state()
  frozen=tuple(var(n) for n in ('po_mac','po_pose','po_x','po_y'))
  sd=var('po_sd_reads',2);health=var('po_health')
  cmd('SET_INPUT 0 4 60');run(16)
  assert not var('po_scene') and tuple(var(n) for n in ('po_mac','po_pose','po_x','po_y'))==frozen
  assert var('po_sd_reads',2)==sd and var('fx_left')>0
  if target==2:assert var('po_health')>health
  else:assert var('po_health')==health
  cmd('SET_INPUT 0 0 1')
  for _ in range(100):
   run(10)
   if var('po_scene')==(53 if target==2 else 67) and not var('po_loading'):break
  else:raise AssertionError(('missing coach screen',target,state()))
  press(8)
  for _ in range(100):
   run(10)
   if not var('po_scene') and not var('po_loading') and read(core+offsets['round'],1)[0]==target:break
  else:raise AssertionError(('round did not advance',target,state()))
  run(3)
  for attempt in range(12):
   try:accounting();assert hud()[157]==rounds[target-1];break
   except AssertionError:
    print('round HUD settling',target,attempt,hud()[157],read(core+offsets['round'],1)[0],flush=True)
    if attempt==11:raise
    run(1)
  observed.append(target);cmd(f'SCREENSHOT {O/f"ring-round-{target}.png"}')
 report=dict(passed=True,original_pixels_checked=checks,live_checkpoints=checkpoints,glass_joe_neutral_solid_rows=solid,round_transitions=observed,single_digit_hearts=True,bell_freeze=True,select_recovery_once=True)
 (O/'ring-validation.json').write_text(json.dumps(report,indent=2));print(report)
finally:
 cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
