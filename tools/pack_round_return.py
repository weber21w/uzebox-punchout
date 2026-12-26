"""Build and replay-check an isolated RAW1 later-round entrance prototype.

The captured HUD is reference-only until a live HUD overlay is implemented.
No release resources are modified. The output uses the existing scene decoder.
"""
import argparse,json,pickle,zlib,struct,hashlib
from pathlib import Path
from build_bout_intros import changes
from extract_playable_audio import encode

def build(source,destination):
 d=pickle.loads(zlib.decompress(source.read_bytes()));mapping={};palette=[None]*256
 events=[];frames=[];old_palette=bytes(768);old_pixels=None;first=d['frames'][0][0]
 for time,raw in d['frames'][:-1]:
  # Same 200-line crop as the production resident intro.
  raw=raw[20*240:44*240]+raw[48*240:224*240]+bytes(32*240)
  triples=[raw[a:a+3] for a in range(0,len(raw),3)];used=set(triples);assert len(used)<=256
  for t in sorted(used):
   if t in mapping:continue
   slot=next(i for i,v in enumerate(palette) if v not in used)
   if palette[slot] is not None:del mapping[palette[slot]]
   palette[slot]=t;mapping[t]=slot
  rgb=bytes(palette[i][c] if palette[i] else 0 for c in range(3) for i in range(256));pixels=bytes(mapping[t] for t in triples)
  if old_pixels is None:base=bytearray(512)+rgb+pixels;initial=bytes(base)
  else:
   events.append(time-first)
   events.extend((0x8000+a,bytes(p)) for a,p in changes(old_palette,rgb))
   events.extend((1280+a,bytes(p)) for a,p in changes(old_pixels,pixels))
   events.append((65535,None))
  frames.append((time-first,raw));old_palette=rgb;old_pixels=pixels
 events.extend((d['duration']-first,(65534,None)))
 base+=bytes((-len(base))%512);audio=len(base)
 base+=struct.pack('<5H',10,0,0,0,0)+encode(d['audio'][first:],None)+bytes(17)
 pool=bytearray();offsets={}
 for payload in sorted({p for e in events if isinstance(e,tuple) for p in [e[1]] if p is not None},key=lambda p:(-len(p),p)):
  at=pool.find(payload)
  if at<0:at=len(pool);pool+=payload
  offsets[payload]=at
 pool_base=len(base);base+=pool;stream=len(base);assert stream<65536
 commands=bytearray()
 for event in events:
  if isinstance(event,int):commands+=struct.pack('<H',event);continue
  dst,p=event;commands+=struct.pack('<H',dst)
  if p is not None:commands+=struct.pack('<BH',len(p),pool_base+offsets[p])
 base+=commands+bytes(256);base+=bytes((-len(base))%512);assert len(base)<=131072
 base[:4]=b'PSC2';struct.pack_into('<I',base,4,len(base));struct.pack_into('<HBB',base,8,audio,1,0)
 struct.pack_into('<H',base,256,stream);base[260:264]=b'RAW1'
 framebuffer=bytearray(initial[1280:]);pal=bytearray(initial[512:1280]);at=0
 for i,(time,raw) in enumerate(frames):
  if i:
   due=struct.unpack_from('<H',commands,at)[0];at+=2;assert due==time
   while True:
    dst=struct.unpack_from('<H',commands,at)[0];at+=2
    if dst==65535:break
    n,offset=struct.unpack_from('<BH',commands,at);at+=3;p=base[offset:offset+n]
    if dst&32768:pal[dst&32767:(dst&32767)+n]=p
    else:framebuffer[dst-1280:dst-1280+n]=p
  assert bytes(pal[c*256+v] for v in framebuffer for c in range(3))==raw,(d['round'],time)
 assert struct.unpack_from('<HH',commands,at)==(d['duration']-first,65534)
 destination.write_bytes(base)
 report=dict(passed=True,match=d['match'],round=d['round'],bytes=len(base),frames=len(frames),duration=d['duration']-first,
  clock_start=d['clock_start']-first,decoder='existing RAW1',display_lines=200,extra_resource_ids=0,
  commands_bytes=len(commands),dictionary_bytes=len(pool),audio_bytes=pool_base-audio,
  source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),scope=__doc__.strip(),ready_for_release=False)
 destination.with_suffix('.json').write_text(json.dumps(report,indent=2));return report
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('destination',type=Path)
 a=p.parse_args();print(json.dumps(build(a.source,a.destination),indent=2))
