"""Resident fight + lossless streamed original entrance, sharing 128 KiB SPI RAM."""
from pathlib import Path
import struct,json
from capture_bout_intros import capture
from extract_playable_audio import encode
from build_bout_intros import changes
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
def build():
 reports=[];scenes=json.loads((O/'scenes.json').read_text())[:68]
 for match in range(14):
  data=capture(match);mapping={};palette=[None]*256;old_pixels=None;old_palette=bytes(768);stream=bytearray();frames=[]
  first=data['frames'][0][0];largest=0
  for time,raw in data['frames'][:-1]:
   triples=[raw[a:a+3] for a in range(0,len(raw),3)];used=set(triples);assert len(used)<=256
   for t in sorted(used):
    if t in mapping:continue
    slot=next(i for i,v in enumerate(palette) if v not in used)
    if palette[slot] is not None:del mapping[palette[slot]]
    palette[slot]=t;mapping[t]=slot
   rgb=bytes(palette[i][c] if palette[i] else 0 for c in range(3) for i in range(256));pixels=bytes(mapping[t] for t in triples)
   if old_pixels is None:initial=bytearray(512)+rgb+pixels
   else:
    begin=len(stream);stream+=struct.pack('<H',time-first)
    for a,p in [(0x8000+a,p) for a,p in changes(old_palette,rgb,3)]+[(1280+a,p) for a,p in changes(old_pixels,pixels,3)]:stream+=struct.pack('<HB',a,len(p))+p
    stream+=b'\xff\xff';largest=max(largest,len(stream)-begin)
   frames.append((time-first,raw));old_palette=rgb;old_pixels=pixels
  stream+=struct.pack('<HH',data['duration']-first,65534)
  # Decode the serialized bytes and compare every original RGB frame.
  pal=bytearray(initial[512:1280]);fb=bytearray(initial[1280:]);at=0
  for frame,(t,raw) in enumerate(frames):
   if frame:
    assert struct.unpack_from('<H',stream,at)[0]==t;at+=2
    while True:
     to=struct.unpack_from('<H',stream,at)[0];at+=2
     if to==65535:break
     n=stream[at];at+=1;payload=stream[at:at+n];at+=n
     if to&32768:pal[to&32767:(to&32767)+n]=payload
     else:fb[to-1280:to-1280+n]=payload
   assert bytes(pal[c*256+v] for v in fb for c in range(3))==raw,(match,frame)
  assert struct.unpack_from('<HH',stream,at)==(data['duration']-first,65534)
  initial+=bytes(19968-len(initial));audio=19968
  initial+=struct.pack('<5H',10,0,0,0,0)+encode(data['audio'][first:],None)+bytes(17)
  assert len(initial)<=24576,(match,'intro audio',len(initial))
  initial+=bytes(24576-len(initial));initial+=(stream[:8192]+bytes(8192))[:8192]
  fight=(O/f'PF{match:02}.DAT').read_bytes();assert fight[:4]==b'PFA4'
  initial+=fight;load_bytes=len(initial);assert load_bytes<=131072
  tail=stream[8192:];tail+=bytes((-len(tail))%512)
  initial[:4]=b'PSC2';struct.pack_into('<I',initial,4,load_bytes);struct.pack_into('<HBB',initial,8,audio,0,1);struct.pack_into('<HH',initial,256,24576,len(tail)//512)
  (O/f'SC{68+match}.DAT').write_bytes(initial+tail)
  report=dict(name=f'entrance-{match:02}',resource=82+match,bytes=load_bytes,next=0,song=0,audio=audio,stream=24576,frames=len(frames),duration=data['duration']-first,events_bytes=len(stream),largest_frame_packet=largest,streamed_sectors=len(tail)//512,stream_buffer_bytes=8192,resident_fight_bytes=len(fight),pixels_verified=True,music=data['events'])
  reports.append(report);print('STREAMED INTRO',match,load_bytes,len(tail),largest,flush=True)
 (O/'streamed-entrances.json').write_text(json.dumps(reports,indent=2));(O/'scenes.json').write_text(json.dumps(scenes+reports,indent=2))
if __name__=='__main__':build()
