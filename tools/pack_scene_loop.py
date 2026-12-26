"""Append verified looping framebuffer patches to a static PSC2 resource."""
import struct
from build_bout_intros import changes
from pose_codec import pack

def append_loop(raw,initial,frames):
 raw=bytearray(raw);events=[];old=initial
 for time,now in frames:
  events.append(time)
  for a,payload in changes(old,now):events.append((1280+a,bytes(payload)))
  events.append((65535,None));old=now
 events.extend((frames[-1][0],(65533,None)))
 pool=bytearray();offsets={}
 for payload in sorted({p for e in events if isinstance(e,tuple) for p in [e[1]] if p is not None},key=lambda p:(-len(p),p)):
  at=pool.find(payload)
  if at<0:at=len(pool);pool+=payload
  offsets[payload]=at
 base=len(raw);raw+=pool;stream=len(raw);assert stream<65536
 commands=bytearray()
 replay=bytearray(initial);expected=iter(frames)
 for e in events:
  if isinstance(e,int):commands+=struct.pack('<H',e);continue
  dst,p=e;commands+=struct.pack('<H',dst)
  if p is not None:
   commands+=struct.pack('<BH',len(p),base+offsets[p]);replay[dst-1280:dst-1280+len(p)]=raw[base+offsets[p]:base+offsets[p]+len(p)]
  elif dst==65535:assert replay==next(expected)[1]
 raw+=commands+bytes(256);raw+=bytes((-len(raw))%512);raw[260:264]=b'RAW1'
 assert len(raw)<=131072
 struct.pack_into('<I',raw,4,len(raw));struct.pack_into('<H',raw,256,stream)
 return raw
