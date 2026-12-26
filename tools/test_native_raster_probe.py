from pathlib import Path
import sys,struct,json
from PIL import Image,ImageChops,ImageDraw
W=Path(__file__).resolve().parent;R=W.parent if W.name=='tools' else Path('C:/uzebox-master/demos/PunchOut')
sys.path.insert(0,str(R/'tools'))
import playable_probe as p
from capture_bout_intros import capture
O=R/'default/native-raster-prototype' if W.name=='tools' else W/'native-raster-build';p.symbols.clear()
for line in (O/'symbols.txt').read_text().splitlines():
 fields=line.split()
 if len(fields) in (3,4):p.symbols[fields[-1]]=int(fields[0],16)&65535
def write(region,address,data):
 for i in range(0,len(data),64):
  p.cmd(f'WRITE_MEM {region} {address+i} '+' '.join(map(str,data[i:i+64])))
def put(name,value):write('SRAM',p.symbols[name]&4095,bytes([value]))
def render(raw, cropped=True):
 colors=sorted({raw[i:i+3] for i in range(0,len(raw),3)})
 mapping={c:i for i,c in enumerate(colors)}
 palette=bytes(colors[i][c] if i<len(colors) else 0 for c in range(3) for i in range(256))
 pixels=bytearray();commands=bytearray()
 for y in range(232):
  row=raw[y*240:(y+1)*240];color=row[0];lo=0;hi=240
  if cropped:
   while lo<hi and row[lo:lo+3]==bytes([color])*3:lo+=3
   while hi>lo and row[hi-3:hi]==bytes([color])*3:hi-=3
  if lo==hi:lo=0;hi=3
  commands+=struct.pack('<HBBB',(2304 if cropped else 1280)+len(pixels),lo//3,(hi-lo)//3,color)
  pixels.extend(mapping[row[x:x+3]] for x in range(lo,hi,3))
 write('SPIRAM',2304 if cropped else 1280,pixels);write('SRAM',p.symbols['core']&4095,commands)
 write('SRAM',256,palette);put('po_scene_palette',1)
 return len(pixels)

try:
 p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 0');p.cmd('EMU_SET system_messages 0');p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.run(1200)
 checks=[]
 for match in (0,8,11,13):
  frames=capture(match)['frames'][:-1]
  for index in (0,len(frames)//2,len(frames)-1):
   raw=frames[index][1];render(raw,False);put('po_scene',249);p.run(3)
   reference=O/'reference-raster.png';p.cmd(f'SCREENSHOT {reference}')
   expected=Image.open(reference).convert('RGB').crop((10,20,620,247))
   size=render(raw);put('po_scene',250)
   p.cmd('SCANLINE_PROFILE ENABLE');p.run(4)
   rows=[]
   for y in range(15,247,16):rows+=p.cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
   assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows),(match,index,sorted({r['line_cycles'] for r in rows}))
   shot=O/f'native-raster-{match}-{index}.png';p.cmd(f'SCREENSHOT {shot}')
   actual=Image.open(shot).convert('RGB').crop((10,20,620,247))
   difference=ImageChops.difference(expected,actual)
   # CUzeBox API notifications overlap the bottom-left of the game regardless
   # of SystemMessages. Compare all other pixels inside the captured border.
   ImageDraw.Draw(difference).rectangle((0,219,209,226),fill=0)
   box=difference.getbbox()
   assert box is None,(match,index,box)
   checks.append(dict(match=match,index=index,bytes=size,cycles=1820,unobscured_pixels_equal=True))
   print(checks[-1],flush=True)
 (O/'raster-validation.json').write_text(json.dumps(dict(passed=True,checks=checks),indent=2))
finally:p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 1');p.cmd('EMU_SET system_messages 1')
