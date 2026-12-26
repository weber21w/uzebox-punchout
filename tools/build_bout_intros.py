"""Package original entrance frames as timed SPI framebuffer/palette patches."""
from pathlib import Path
import json,struct,sys
from capture_bout_intros import capture,O
from extract_playable_audio import encode
from pose_codec import pack
OUT=O.parent

def changes(previous,current,gap=3):
 i=0
 while i<len(current):
  if previous[i]==current[i]:i+=1;continue
  start=i;end=i+1;i+=1
  while i<len(current) and i-start<128:
   if previous[i]!=current[i]:end=i+1
   elif i-end>=gap:break
   i+=1
  yield start,current[start:end]

def build(match):
 data=capture(match);mapping={};palette=[None]*256;old_pixels=None;old_palette=bytes(768);events=[];first=data['frames'][0][0]
 def event(address,payload):events.append((address,bytes(payload)))
 for time,raw in data['frames'][:-1]:
  triples=[raw[a:a+3] for a in range(0,len(raw),3)];used=set(triples);assert len(used)<=256
  for t in sorted(used):
   if t in mapping:continue
   slot=next(i for i,v in enumerate(palette) if v not in used)
   if palette[slot] is not None:del mapping[palette[slot]]
   palette[slot]=t;mapping[t]=slot
  rgb=bytes((palette[i][c] if palette[i] else 0) for c in range(3) for i in range(256));pixels=bytes(mapping[t] for t in triples)
  if old_pixels is None:
   base=bytearray(512)+rgb+pixels;initial=bytes(base)
  else:
   events.append(time-first)
   for a,payload in changes(old_palette,rgb,2 if match==11 else 3):event(0x8000+a,payload)
   for a,payload in changes(old_pixels,pixels,2 if match==11 else 3):event(1280+a,payload)
   events.append((65535,None))
  old_palette=rgb;old_pixels=pixels
 # Sentinel hands control to the live fight only after the original approach.
 events.extend((data['duration']-first,(65534,None)))
 base+=bytes((-len(base))%512);audio=len(base);base+=struct.pack('<5H',10,0,0,0,0)+encode(data['audio'][first:],None)+bytes(17)
 pool=bytearray();offsets={}
 for payload in sorted({p for e in events if isinstance(e,tuple) for p in [e[1]] if p is not None},key=lambda p:(-len(p),p)):
  at=pool.find(payload)
  if at<0:
   overlap=next((n for n in range(min(len(pool),len(payload)-1),0,-1) if pool[-n:]==payload[:n]),0)
   at=len(pool)-overlap;pool+=payload[overlap:]
  offsets[payload]=at
 pool_base=len(base);base+=pool;assert len(base)<65536,(match,'dictionary',len(base))
 stream=len(base);packed=bytearray()
 for event in events:
  if isinstance(event,int):packed+=struct.pack('<H',event);continue
  dst,payload=event
  packed+=struct.pack('<H',dst)
  if payload is not None:packed+=struct.pack('<BH',len(payload),pool_base+offsets[payload])
 # Group and delta-code five byte columns in 320-byte blocks. The tiny
 # decoder borrows the scene-idle po_lines buffer as its staging buffer.
 staged=bytearray();padded=packed+bytes((-len(packed))%320)
 for start in range(0,len(padded),320):
  block=padded[start:start+320]
  for channel in range(5):
   previous=0
   for value in block[channel::5]:staged.append((value-previous)&255);previous=value
 compressed=pack(staged)
 decoded=bytearray();at=0
 while at<len(compressed):
  token=compressed[at];at+=1
  if token&128:
   distance=compressed[at];at+=1
   for _ in range((token&127)+3):decoded.append(decoded[-distance])
  else:decoded+=compressed[at:at+token];at+=token
 replay=bytearray()
 for start in range(0,len(decoded),320):
  block=bytearray(320)
  for channel in range(5):
   previous=0
   for j in range(64):previous=(previous+decoded[start+channel*64+j])&255;block[channel+j*5]=previous
  replay+=block
 assert replay==padded
 base+=compressed+bytes(256);base+=bytes((-len(base))%512)
 assert len(base)<=131072,(match,len(base))
 base[:4]=b'PSC2';struct.pack_into('<I',base,4,len(base));struct.pack_into('<HBB',base,8,audio,0,0);struct.pack_into('<H',base,256,stream)
 (OUT/f'SC{68+match}.DAT').write_bytes(base)
 # Replay the compact dictionary commands against each original captured frame.
 framebuffer=bytearray(initial[1280:]);pal=bytearray(initial[512:1280]);at=0
 for frame,(time,raw) in enumerate(data['frames'][:-1]):
  if frame:
   t=struct.unpack_from('<H',packed,at)[0];at+=2;assert t==time-first
   while True:
    dst=struct.unpack_from('<H',packed,at)[0];at+=2
    if dst==65535:break
    n,source=struct.unpack_from('<BH',packed,at);at+=3;payload=base[source:source+n]
    if dst>=0x8000:pal[dst-0x8000:dst-0x8000+n]=payload
    else:framebuffer[dst-1280:dst-1280+n]=payload
  assert bytes(pal[c*256+v] for v in framebuffer for c in range(3))==raw,(match,time)
 report=dict(name=f'entrance-{match:02}',resource=82+match,bytes=len(base),next=0,song=0,audio=audio,stream=stream,frames=len(data['frames'])-1,duration=data['duration']-first,events_bytes=len(compressed),uncompressed_events_bytes=len(packed),dictionary_bytes=len(pool),music=data['events'])
 print(report,flush=True);return report
if __name__=='__main__':
 matches=list(map(int,sys.argv[1:])) if len(sys.argv)>1 else list(range(14))
 reports=[build(i) for i in matches]
 if len(matches)==14:
  (OUT/'entrances.json').write_text(json.dumps(reports,indent=2))
  scenes=json.loads((OUT/'scenes.json').read_text())[:68]
  # First-round profiles route through command 6: selected opponent entrance.
  for i in range(39,53):
   path=OUT/f'SC{i-14}.DAT';b=bytearray(path.read_bytes());b[10]=6;path.write_bytes(b);scenes[i-14]['next']=6
  (OUT/'scenes.json').write_text(json.dumps(scenes+reports,indent=2))
