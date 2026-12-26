from pathlib import Path
import sys
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'tools'))
from screen_capture import Memory,CPU,render,profile_pixels,NES_RGB,rgb_to_uzebox332
from test_profile_animation import frames
from PIL import Image
m=Memory();m[0x10]=16;m[1]=0;c=CPU(m);c.call(0xaae5);c.call(0xab4e);m[6]=1;m[0]=0xfe;c.call(0xbae3,maxsteps=500000);c.call(0xbbaa)
raw=(R/'default/playable/SC25.DAT').read_bytes();seq,duration=frames(raw);pal=raw[512:1280];checked=0
for tick in range(481):
 if tick:m[0x1e]=tick&255;c.call(0xbe1a)
 if tick%4:continue
 native=render(m,crop=False)
 adjusted=profile_pixels(m)
 # Complete opponent portrait must stay fixed spatially, including both old seams.
 for y in range(40,128):
  assert adjusted[(y-8)*240+144:(y-8)*240+224]==native[y*256+152:y*256+232],('centering clips portrait',tick,y)
 ids=next(p for t,p in reversed(seq) if t<=tick)
 decoded=bytes(pal[c*256+v] for v in ids for c in range(3))
 expected=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in adjusted)
 for y in range(32,120):assert decoded[y*240+144:y*240+224]==expected[y*240+144:y*240+224],('packed portrait differs',tick,y)
 checked+=1
 if tick==120:
  im=Image.new('RGB',(240,232));im.putdata([((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85) for v in decoded]);im.save(R/'default/playable/joe-profile-fixed.png')
print('PASS',checked,'Joe animation samples: complete portrait matches ROM renderer, including both former seams')
