"""Capture and package the ROM's New Game glove/advice transition."""
from pathlib import Path
import struct,json,hashlib
from screen_capture import CPU,render,NES_RGB,rgb_to_uzebox332
from capture_bout_intros import IntroMemory
from extract_playable_audio import encode
from build_bout_intros import changes
from PIL import Image
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
def capture():
 m=IntroMemory();m[0x10]=16;c=CPU(m);c.call(0xaae5);c.call(0xab4e);c.call(0xb6cb);c.a=5;c.call(0xbc5f)
 m[0xf2]=128;m[0x4b0]=129
 frames=[];audio=[];cache={};last=None
 def field():
  nonlocal last
  key=bytes(m[0x480:0x4a0])+bytes(m.banks)+bytes(m[0x200:0x300])+bytes(m[0x10:0x15])+bytes([m[0xa9]])
  if key not in cache:cache[key]=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in render(m))+bytes(240*8)
  pixels=cache[key]
  if pixels!=last:frames.append((len(audio),pixels));last=pixels
  m[0xa000]=8;c.call(0x8000);audio.append(m.apu.state());m.apu.finish_field();m[0xa000]=12
 for _ in range(256):
  c.call(0xbc1f);field()
  if not m[0x4b0]:break
 else:raise AssertionError('opening palette script did not finish')
 c.x=160;c.call(0xaf3a)
 for pose in (12,14,16,18):
  m[0xa1]=pose;c.call(0xc850)
  field();field()
 m[0x14]+=1
 for _ in range(96):field()
 return frames,audio

def build():
 frames,audio=capture();mapping={};palette=[None]*256;old_rgb=bytes(768);old_pixels=None;events=[];base=None
 for time,raw in frames:
  triples=[raw[a:a+3] for a in range(0,len(raw),3)];used=set(triples);assert len(used)<=256
  for t in sorted(used):
   if t in mapping:continue
   slot=next(i for i,v in enumerate(palette) if v not in used)
   if palette[slot] is not None:del mapping[palette[slot]]
   palette[slot]=t;mapping[t]=slot
  rgb=bytes(palette[i][c] if palette[i] else 0 for c in range(3) for i in range(256));pixels=bytes(mapping[t] for t in triples)
  if base is None:base=bytearray(512)+rgb+pixels
  else:
   events.append(time)
   events += [(32768+a,bytes(p)) for a,p in changes(old_rgb,rgb)]
   events += [(1280+a,bytes(p)) for a,p in changes(old_pixels,pixels)]
   events.append((65535,None))
  old_rgb,old_pixels=rgb,pixels
 events.extend((len(audio),(65534,None)))
 base+=bytes((-len(base))%512);audio_at=len(base);base+=struct.pack('<5H',10,0,0,0,0)+encode(audio,None)+bytes(17)
 pool=bytearray();offsets={}
 for p in sorted({p for e in events if isinstance(e,tuple) for p in [e[1]] if p is not None},key=lambda p:(-len(p),p)):
  at=pool.find(p)
  if at<0:at=len(pool);pool+=p
  offsets[p]=at
 pool_at=len(base);base+=pool;stream=len(base);assert stream<65536
 for e in events:
  if isinstance(e,int):base+=struct.pack('<H',e);continue
  dst,p=e;base+=struct.pack('<H',dst)
  if p is not None:base+=struct.pack('<BH',len(p),pool_at+offsets[p])
 base+=bytes(256);base+=bytes((-len(base))%512)
 base[:4]=b'PSC2';struct.pack_into('<I',base,4,len(base));struct.pack_into('<HBB',base,8,audio_at,4,0);struct.pack_into('<H',base,256,stream);base[260:264]=b'RAW1'
 assert len(base)<=131072
 (O/'SC99.DAT').write_bytes(base)
 title=bytearray((O/'SC0.DAT').read_bytes());title[10]=113;(O/'SC0.DAT').write_bytes(title)
 scenes=json.loads((O/'scenes.json').read_text());scenes[0]['next']=113;(O/'scenes.json').write_text(json.dumps(scenes,indent=2))
 report=dict(resource=113,name='keep-it-clean',bytes=len(base),duration_fields=len(audio),animation_frames=len(frames),audio=audio_at,next=4,rom_sha256=hashlib.sha256((R/'assets/punchout.nes').read_bytes()).hexdigest())
 (O/'opening.json').write_text(json.dumps(report,indent=2))
 final=frames[-1][1];im=Image.new('RGB',(240,232));im.putdata([((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85) for v in final]);im.save(O/'scene-keep-it-clean.png')
 print('OPENING',report,flush=True)
if __name__=='__main__':build()
