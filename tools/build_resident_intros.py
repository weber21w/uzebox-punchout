"""Lossless, SD-free intro playback with a compressed resident fight atlas."""
from pathlib import Path
import json,struct,zlib,hashlib
from capture_bout_intros import capture,O
from build_bout_intros import changes
from extract_playable_audio import encode
from resident_lz import pack,verify_inplace,unpack,_convert,_optimal
from resident_deflate import pack as deflate
OUT=O.parent
def compressed(data,w,optimal=False,window_bytes=None):
 data=bytes(data)
 cache=OUT/'resident-byte-codec-cache';cache.mkdir(exist_ok=True);p=cache/(('optimal-' if optimal else '')+hashlib.sha256(bytes([w])+(struct.pack('<H',window_bytes) if window_bytes else b'')+data).hexdigest()+'.bin')
 if not p.exists():p.write_bytes(_optimal(data,w,window_bytes) if window_bytes else pack(data,w) if optimal else _convert(deflate(data,min(w,14))))
 b=p.read_bytes();assert unpack(b,len(data))==data;return b
def build():
 captures=[capture(m) for m in range(14)]
 reports=[];scenes=json.loads((OUT/'scenes.json').read_text())[:68]
 for i,scene in enumerate(scenes):scene['bytes']=(OUT/f'SC{i}.DAT').stat().st_size
 inputs=[Path(__file__),Path(__file__).with_name('capture_bout_intros.py'),Path(__file__).with_name('resident_deflate.py'),Path(__file__).with_name('resident_lz.py'),Path(__file__).with_name('extract_playable_audio.py'),Path(__file__).with_name('build_bout_intros.py')]
 inputs += [OUT/f'PF{i:02}.DAT' for i in range(14)]+[O/f'{i:02}.bin' for i in range(14)]
 digest=hashlib.sha256(b''.join(hashlib.sha256(p.read_bytes()).digest() for p in inputs)).hexdigest();cache=OUT/'resident-intro-cache.json'
 if cache.exists():
  prior=json.loads(cache.read_text())
  if prior['inputs']==digest and all(hashlib.sha256((OUT/f'SC{68+i}.DAT').read_bytes()).hexdigest()==h for i,h in enumerate(prior['outputs'])):
   reports=json.loads((OUT/'resident-entrances.json').read_text());(OUT/'scenes.json').write_text(json.dumps(scenes+reports,indent=2));print('RESIDENT INTROS verified cache: all 14',flush=True);return
 for m in range(14):
  d=capture(m);first=d['frames'][0][0];colors=sorted({raw[a:a+3] for _,raw in d['frames'][:-1] for a in range(0,len(raw),3)})
  mapping={v:i for i,v in enumerate(colors)} if len(colors)<=256 else {};palette=(colors+[None]*256)[:256] if mapping else [None]*256
  frames=[]
  for t,raw in d['frames'][:-1]:
   triples=[raw[a:a+3] for a in range(0,len(raw),3)];used=set(triples)
   for v in sorted(used):
    if v in mapping:continue
    slot=next(i for i,c in enumerate(palette) if c not in used)
    if palette[slot] is not None:del mapping[palette[slot]]
    palette[slot]=v;mapping[v]=slot
   rgb=bytes(palette[i][c] if palette[i] else 0 for c in range(3) for i in range(256));pixels=bytes(mapping[v] for v in triples)
   assert bytes(rgb[c*256+v] for v in pixels for c in range(3))==raw
   frames.append((t-first,rgb,pixels))
  variants=[]
  for gap in ((2,4,6,8,9,10,11,12,14,16,18,20,24,32,48,64) if m in (8,11) else (6,12)):
   stream=bytearray()
   for (t,rgb,pixels),(_,old_rgb,old_pixels) in zip(frames[1:],frames):
    stream+=struct.pack('<H',t);previous=0
    spans=[(32768+a,p) for a,p in changes(old_rgb,rgb,3)]+[(1280+a,p) for a,p in changes(old_pixels,pixels,gap)]
    for a,p in spans:stream+=struct.pack('<BH',len(p),(a-previous)&65535)+p;previous=a+len(p)
    stream.append(0)
   stream+=struct.pack('<HB',d['duration']-first,255)
   for w in (13,14):
    packed=compressed(stream+bytes((-len(stream))%256),w,m in (8,11) and gap in (6,12,24,32) and w==14);variants.append((len(packed)+(1<<w),1<<w,gap,packed,bytes(stream)))
   if m in (8,11) and gap in (9,10,11,12,14,18,20):
    for window_bytes in ((12288,12800,13056,13312,13568,13824,14336,15360) if gap in (10,12) else (13312,)):
     packed=compressed(stream+bytes((-len(stream))%256),14,True,window_bytes);variants.append((len(packed)+window_bytes,window_bytes,gap,packed,bytes(stream)))
  _,minimum_window,gap,packed,stream=min(variants,key=lambda x:x[0])
  # Replay serialized commands against every original capture.
  rgb=bytearray(frames[0][1]);pixels=bytearray(frames[0][2]);at=0
  for t,pal,fb in frames[1:]:
   assert struct.unpack_from('<H',stream,at)[0]==t;at+=2;previous=0
   while stream[at]:
    n,delta=struct.unpack_from('<BH',stream,at);at+=3;dst=(previous+delta)&65535;payload=stream[at:at+n];at+=n;previous=dst+n
    if dst&32768:rgb[dst&32767:(dst&32767)+n]=payload
    else:pixels[dst-1280:dst-1280+n]=payload
   at+=1;assert rgb==pal and pixels==fb,(m,t)
  assert struct.unpack_from('<HB',stream,at)==(d['duration']-first,255)
  raw=bytearray(512)+frames[0][1]+frames[0][2];# Framebuffer ends exactly at 19840; no sector alignment is needed for audio.
  assert len(raw)==19840;audio=len(raw)
  raw+=struct.pack('<5H',10,0,0,0,0)+encode(d['audio'][first:],None)+bytes(17)
  command_base=len(raw);raw+=packed
  fight=(OUT/f'PF{m:02}.DAT').read_bytes();fight_packed=compressed(fight,15,m in (8,11));fight_at=131072-len(fight_packed);window=next((v for v in (32768,16384,15360,14336,13824,13568,13312,13056,12800,12288,8192) if v>=minimum_window and ((fight_at-v+1280)&~255)>=len(raw)),minimum_window);history=(fight_at-window+1280)&~255
  assert command_base<65536 and 65536<=history<fight_at<131072
  assert len(fight)%512==0 and len(fight)//512<256
  assert len(raw)<=history,(m,len(raw),history)
  free=history-len(raw);raw+=bytes(fight_at-len(raw));raw+=fight_packed
  margin=verify_inplace(fight_packed,fight_at,32768,fight)
  raw[:4]=b'PSC2';struct.pack_into('<I',raw,4,len(raw));struct.pack_into('<HBB',raw,8,audio,0,2)
  struct.pack_into('<H',raw,256,command_base);struct.pack_into('<IIHB',raw,258,history,fight_at,window,len(fight)//512);assert len(stream)>8192;struct.pack_into('<H',raw,270,(len(stream)+255)//256)
  # Preserve the clock phase already elapsed while the entry scripts finish.
  ram=d['handoff_ram'];seconds=180-(ram[0x302]*60+ram[0x304]*10+ram[0x305])
  raw[272:277]=bytes((seconds//60,seconds%60,ram[0x306],ram[0x307],2))
  (OUT/f'SC{68+m}.DAT').write_bytes(raw)
  report=dict(name=f'entrance-{m:02}',resource=82+m,bytes=len(raw),next=0,song=2,audio=audio,stream=command_base,frames=len(frames),duration=d['duration']-first,events_bytes=len(packed),raw_events_bytes=len(stream),window=window,gap=gap,fight_bytes=len(fight),compressed_fight_bytes=len(fight_packed),free_spi_bytes=free,inplace_margin=margin,pixels_verified=True,music=d['events'],entry_tail=d['entry_tail'],entry_version=2)
  reports.append(report);print('RESIDENT INTRO',m,'free',free,'fight',len(fight_packed),'commands',len(packed),flush=True)
 cache.write_text(json.dumps(dict(inputs=digest,outputs=[hashlib.sha256((OUT/f'SC{68+i}.DAT').read_bytes()).hexdigest() for i in range(14)])))
 (OUT/'resident-entrances.json').write_text(json.dumps(reports,indent=2));(OUT/'scenes.json').write_text(json.dumps(scenes+reports,indent=2))
if __name__=='__main__':build()
