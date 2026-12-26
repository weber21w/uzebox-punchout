"""Run the original entrance NMI/scripts offline; export timed RGB frames and APU controls."""
from pathlib import Path
import sys,json,zlib,pickle
from functools import lru_cache
from screen_capture import Memory,CPU,prg,chr_rom,NES_RGB,rgb_to_uzebox332
from punchout_apu import Apu
from PIL import Image
R=Path(__file__).resolve().parents[1];O=R/'default/playable/entrances';O.mkdir(exist_ok=True)
class IntroMemory(Memory):
 def __init__(self):
  self.apu=Apu();self.events=[];self.frame=0
  super().__init__()
 def __setitem__(self,k,v):
  if isinstance(k,int):
   if k==0xf2 and v:self.events.append((self.frame,v))
   if 0x4000<=k<=0x4017:self.apu.write(k,v)
  # Unlike static setup captures, NMI changes the hardware increment directly.
  if k==0x2007:
   old=self[0x10];bytearray.__setitem__(self,0x10,self[0x2000]);super().__setitem__(k,v);bytearray.__setitem__(self,0x10,old)
  else:super().__setitem__(k,v)
@lru_cache(None)
def pattern(bank,tile,row):
 a=bank*4096+tile*16+row
 return bytes(((chr_rom[a]>>bit)&1)|(((chr_rom[a+8]>>bit)&1)<<1) for bit in range(7,-1,-1))
def render(m):
 pixels=bytearray(256*232);mask=bytearray(len(pixels));high=0
 for y in range(232):
  # The original 8x16 modes change horizontal scroll at sprite zero.
  scroll=(m[0x15]+256*m[0x16]) if y>m[0x200] and not m[0x22] else (m[0x13]+256*m[0x14])
  wy=y+m[0x20]
  for column in range(33):
   wx=scroll//8+column;nt=(wx//32)&1;tx=wx%32;ty=wy//8
   base=0x2000+nt*1024;tile=m.ppu[base+ty*32+tx];attr=m.ppu[base+960+(ty//4)*8+tx//4];pal=(attr>>(((ty&2)<<1)|(tx&2)))&3
   row=pattern(m[0x69]&31 if high else 0,tile,wy%8)
   for dx,v in enumerate(row):
    x=column*8+dx-scroll%8
    if x<256:
     pixels[y*256+x]=pal*4+v if v else 0;mask[y*256+x]=v
   if tile in (253,254):high=tile-253
 height=m[0x80]
 # Port sprites have no NES eight-sprite dropout; preserve OAM priority.
 for off in range(0x2fc,0x20b,-4):
  sy,tile,attr,sx=m[off:off+4];sy+=1
  if sy>=232:continue
  bank=m[0x69 if height==16 and tile&1 else 0xa9]&31
  first=tile&254 if height==16 else tile
  for dy in range(height):
   y=sy+dy
   if y>=232:break
   row=(height-1-dy) if attr&128 else dy
   bits=pattern(bank,first+row//8,row%8)
   if attr&64:bits=bits[::-1]
   for dx,v in enumerate(bits):
    x=sx+dx
    if x<256 and v and not(attr&32 and mask[y*256+x]):pixels[y*256+x]=16+(attr&3)*4+v
 pal=[rgb_to_uzebox332(NES_RGB[v&63]) for v in m[0x480:0x4a0]]
 for i in range(0,16,4):pal[i]=pal[i+16]
 return bytes(pal[pixels[y*256+x]] for y in range(0,232) for x in range(8,248))
def capture_native(match):
 path=O/f'{match:02}.bin'
 cached=pickle.loads(zlib.decompress(path.read_bytes())) if path.exists() else None
 if cached and cached.get('entry_version')==2:return cached
 m=IntroMemory();m[0x10]=16;m[1]=match;c=CPU(m);c.call(0xaae5);m[6]=1;c.call(0xab58,maxsteps=500000)
 # Omit only the PPU sprite-zero busy wait; scroll is modeled by the renderer.
 m[0xa09a:0xa09b]=b'\x60';m[4]=255;m[0x1c]=0;m[0x1d]=0;m[0x11]=30
 frames=[];audio=[];last=None;metadata=[];clock_start=None
 prefix=dict(cached['frames'][:-1]) if cached else {}
 for frame in range(1800):
  m.frame=frame
  if frame==3:m[0x22]=1;m[0x1b]=129
  c.push(0x7f);c.push(0);c.push(c.p);c.pc=0xa008;c.depth=0
  for steps in range(100000):
   c.step()
   if c.pc==0x7f00:break
  else:raise RuntimeError((match,frame,hex(c.pc)))
  audio.append(m.apu.state());m.apu.finish_field()
  # 15fps sampling retains original positions, poses and 60Hz durations.
  if frame>=4 and (frame%4==0 or clock_start is not None):
   # Retain the verified prefix while refreshing an older capture.
   raw=prefix.get(frame) if cached and frame<cached['duration'] and frame%4==0 else None
   if raw is None:
    if cached and frame<cached['duration'] and frame%4==0:raw=last
    else:raw=render(m)
   if raw!=last:
    frames.append((frame,raw));last=raw;metadata.append((frame,m[0xb0],m[0xb1],m[0xa1],m[0x61]))
  if frame>10 and m[0x300]==1:
   if clock_start is None:clock_start=frame
   # $B575-$B57D releases BOTH entry scripts, after the clock starts.
   # End before the first neutral/input-processing update.
   if m[0x50]==0x81 and m[0x90]==0x81 and m[0x51]==0x80 and m[0x91]==0:break
 else:raise RuntimeError(('entrance never starts fight',match))
 frames.append((frame+1,None))
 data=dict(frames=frames,audio=audio,events=m.events,positions=metadata,duration=frame+1,entry_version=2,clock_start=clock_start,entry_tail=frame-clock_start,handoff_ram=bytes(m[:2048]))
 path.write_bytes(zlib.compress(pickle.dumps(data),9))
 thumbs=[]
 for _,raw in frames[:-1]:
  im=Image.new('RGB',(240,232));im.putdata([((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85) for v in raw]);thumbs.append(im)
 thumbs[0].save(O/f'{match:02}.gif',save_all=True,append_images=thumbs[1:],duration=[(frames[i+1][0]-frames[i][0])*1000//60 for i in range(len(thumbs))],loop=0)
 for i in (0,len(thumbs)//2,len(thumbs)-1):thumbs[i].save(O/f'{match:02}-{i}.png')
 return data
def capture(match):
 data=capture_native(match)
 if match==11:
  # Sandman's 128 KB package retains the established 15 fps intro cadence.
  # Keep original event times and the exact script-completion boundary.
  data=dict(data)
  data['frames']=[item for item in data['frames'][:-1] if item[0]%4==0]+data['frames'][-1:]
 return data

if __name__=='__main__':
 for match in map(int,sys.argv[1:] or range(14)):
  data=capture(match);triples={raw[a:a+3] for _,raw in data['frames'][:-1] for a in range(0,len(raw),3)}
  print(match,'frames',len(data['frames'])-1,'duration',data['duration'],'triples',len(triples),'music',data['events'],flush=True)
