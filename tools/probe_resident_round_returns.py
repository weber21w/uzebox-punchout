"""Measure literal LZ round returns while retaining the fight and crowd assets."""
from pathlib import Path
import json,struct
from resident_lz import _convert,unpack
from resident_deflate import pack
R=Path(__file__).resolve().parents[1];B=R/'build/resident-round-returns';B.mkdir(exist_ok=True)

def literal_stream(raw,gap=None):
 if gap is not None:return repatched_stream(raw,gap)
 at=131072;out=bytearray()
 while True:
  out+=raw[at:at+2];at+=2;previous=0
  while True:
   dst=struct.unpack_from('<H',raw,at)[0];at+=2
   if dst==65534:out.append(255);return bytes(out)
   if dst==65531:out.append(0);break
   n,src=struct.unpack_from('<BH',raw,at);at+=3
   assert 0<n<255
   out+=struct.pack('<BH',n,(dst-previous)&65535)+raw[65536+src:65536+src+n]
   previous=(dst+n)&65535

def repatched_stream(raw,gap):
 from build_bout_intros import changes
 at=131072;out=bytearray();memory=bytearray(raw[:33024]);palette=bytearray(raw[512:1280]);front=0
 while True:
  out+=raw[at:at+2];at+=2;before=memory[:];prior=palette[:]
  while True:
   dst=struct.unpack_from('<H',raw,at)[0];at+=2
   if dst in (65534,65531):break
   n,src=struct.unpack_from('<BH',raw,at);at+=3;p=raw[65536+src:65536+src+n]
   if dst&32768:palette[dst&32767:(dst&32767)+n]=p
   else:memory[1280+dst:1280+dst+n]=p
  if dst==65534:out.append(255);return bytes(out)
  back=front^1;base=1280+back*16384;previous=0
  spans=[(32768+a,p) for a,p in changes(prior,palette)]
  spans += [(back*16384+a,p) for a,p in changes(before[base:base+15360],memory[base:base+15360],gap)]
  for to,p in spans:
   out+=struct.pack('<BH',len(p),(to-previous)&65535)+p;previous=to+len(p)
  out.append(0);front=back

if __name__=='__main__':
 reports=[]
 for m in range(14):
  cw=(R/f'default/crowd-playable/CW{m:02}.DAT').read_bytes()
  limit=131072-len(cw)-12288
  for rn in (2,3):
   raw=(R/f'build/complete-round-returns/m{m:02}-r{rn}.DAT').read_bytes()
   stream=literal_stream(raw);stream+=bytes((-len(stream))%256)
   # Initial framebuffers + captured audio; discard old payload dictionary.
   audio=struct.unpack_from('<H',raw,8)[0];prefix=raw[:audio]
   start=audio+10;at=start
   while raw[at]:at+=3+int.from_bytes(raw[at+1:at+3],'little').bit_count()
   prefix=raw[:at+20]
   options=[]
   for w in (11,12,13,14):
    packed=_convert(pack(stream,w));assert unpack(packed,len(stream))==stream
    size=(len(prefix)+len(packed)+511)&~511
    history=max(0,size-65536);history=(history+255)&~255
    end=max(size,65536+history+(1<<w)-1280)
    options.append(dict(w=w,packed=len(packed),bytes=size,history=history,free=limit-end))
   reports.append(dict(match=m,round=rn,prefix=len(prefix),events=len(stream),protected_limit=limit,options=options))
   print(reports[-1],flush=True)
 (B/'analysis.json').write_text(json.dumps(reports,indent=2)+'\n')
