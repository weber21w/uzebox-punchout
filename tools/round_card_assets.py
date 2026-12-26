"""Append native round cards to the animated coach's scroll framebuffer."""
import struct
from screen_capture import Memory,CPU,render,NES_RGB,rgb_to_uzebox332

def card_pixels(rn):
 m=Memory();m[0x10]=16;m[1]=0;c=CPU(m);c.call(0xaae5);c.call(0xab4e)
 m[6]=rn;m[0x3d3]=0;m[0]=254;c.call(0xbae3,maxsteps=500000);c.call(0xbbc3)
 m[0x20]=224
 for a in range(0x200,0x300,4):m[a]=248
 pixels=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in render(m))
 assert not any(pixels[:8*240]);return pixels

def append(coach,rn):
 old=bytes(coach);stream=struct.unpack_from('<H',old,256)[0]
 assert not struct.unpack_from('<H',old,8)[0],'Coach cards are silent; relocate audio too if that contract changes'
 used=set(old[1280:19840]);commands=[];at=stream+2
 if old[13]:used.update(old[16:256])
 while True:
  dst=struct.unpack_from('<H',old,at)[0];at+=2
  if dst==65533:break
  if dst==65535:at+=2;continue
  n,src=struct.unpack_from('<BH',old,at);at+=3
  assert dst<19840 and 19840<=src and src+n<=stream
  used.update(old[src:src+n]);commands.append((at-2,src,n))
 palette=[bytes(old[512+i+c*256] for c in range(3)) for i in range(256)]
 mapping={}
 for i,v in enumerate(palette):mapping.setdefault(v,i)
 free=iter(i for i,v in enumerate(palette) if i not in used and v==bytes(3))
 pixels=card_pixels(rn);strip=pixels[8*240:]+bytes(8*240);ids=bytearray()
 for a in range(0,len(strip),3):
  t=strip[a:a+3]
  if t not in mapping:
   slot=next(free);palette[slot]=t;mapping[t]=slot
  ids.append(mapping[t])
 raw=bytearray(old[:19840])+ids+old[19840:]
 for at,src,n in commands:struct.pack_into('<H',raw,at+len(ids),src+len(ids))
 for i,t in enumerate(palette):
  for c in range(3):raw[512+i+c*256]=t[c]
 struct.pack_into('<I',raw,4,len(raw));struct.pack_into('<H',raw,256,stream+len(ids))
 assert bytes(raw[512+v+c*256] for v in raw[19200:37760] for c in range(3))==pixels+bytes(8*240)
 assert all(bytes(raw[512+i+c*256] for c in range(3))==bytes(old[512+i+c*256] for c in range(3)) for i in used)
 raw[10]=8;raw[284:288]=b'RND2';struct.pack_into('<H',raw,288,len(raw)//512)
 return bytes(raw)
