"""Verify all resident intro pixels, audio, fight data, and in-place expansion."""
from pathlib import Path
import json,struct,zlib,hashlib
from capture_bout_intros import capture,O
from extract_playable_audio import encode
from resident_lz import verify_inplace,unpack
OUT=O.parent
reports=json.loads((OUT/'resident-entrances.json').read_text());pixel_count=0
for m,report in enumerate(reports):
 raw=(OUT/f'SC{68+m}.DAT').read_bytes();command=struct.unpack_from('<H',raw,256)[0];history,fight_at,window,sectors=struct.unpack_from('<IIHB',raw,258)
 assert len(raw)==131072 and raw[:4]==b'PSC2' and raw[11]==2
 assert 65536<=history<fight_at and window in (8192,12288,12800,13056,13312,13568,13824,14336,15360,16384,32768)
 assert history%256==0 and command+report['events_bytes']<=history and history+window-1280<=fight_at
 fight=(OUT/f'PF{m:02}.DAT').read_bytes();assert unpack(raw[fight_at:],sectors*512)==fight and len(fight)==sectors*512
 verify_inplace(raw[fight_at:],fight_at,32768,fight)
 stream=unpack(raw[command:command+report['events_bytes']],struct.unpack_from('<H',raw,270)[0]*256);assert len(stream)%256==0
 # Exercise every back-reference and wrap with the physical split history.
 memory=bytearray(raw);decoded=bytearray();source=command;split=history+window-1280
 def physical(index):
  address=history+index%window
  return address-split if address>=split else address
 while len(decoded)<len(stream):
  flags=memory[source];source+=1
  for bit in range(8):
   if len(decoded)==len(stream):break
   if flags&(1<<bit):
    token=memory[source]|memory[source+1]<<8;source+=2
    distance=(token&16383)+1;count=(token>>14)+3
    if count==6:count+=memory[source];source+=1
    for _ in range(count):
     value=memory[physical(len(decoded)-distance)]
     memory[physical(len(decoded))]=value;decoded.append(value)
   else:
    value=memory[source];source+=1
    memory[physical(len(decoded))]=value;decoded.append(value)
 assert decoded==stream,(m,'split history decode')
 assert memory[1280:history]==raw[1280:history] and memory[fight_at:]==raw[fight_at:],(m,'history overlap')
 data=capture(m);first=data['frames'][0][0];palette=bytearray(raw[512:1280]);fb=bytearray(raw[1280:19840]);at=0
 for frame,(time,expected) in enumerate(data['frames'][:-1]):
  if frame:
   assert struct.unpack_from('<H',stream,at)[0]==time-first;at+=2;previous=0
   while stream[at]:
    n,delta=struct.unpack_from('<BH',stream,at);at+=3;assert n<=128;dst=(previous+delta)&65535;previous=dst+n;value=stream[at:at+n];at+=n
    if dst&32768:palette[dst&32767:(dst&32767)+n]=value
    else:fb[dst-1280:dst-1280+n]=value
   at+=1
  pixels=bytearray(55680)
  for c in range(3):pixels[c::3]=bytes(fb).translate(bytes(palette[c*256:(c+1)*256]))
  assert pixels==expected,(m,frame);pixel_count+=len(pixels)
 assert struct.unpack_from('<HB',stream,at)==(data['duration']-first,255)
 audio=struct.unpack_from('<H',raw,8)[0];expected=struct.pack('<5H',10,0,0,0,0)+encode(data['audio'][first:],None)+bytes(17)
 assert raw[audio:audio+len(expected)]==expected
 print('PASS RESIDENT',m,'free',report['free_spi_bytes'],flush=True)
result=dict(passed=True,matches=len(reports),pixels=pixel_count,minimum_free_spi_bytes=min(r['free_spi_bytes'] for r in reports),all_audio=True,all_fight_bytes=True,inplace_expansion=True)
(OUT/'resident-intro-validation.json').write_text(json.dumps(result,indent=2));print(result,flush=True)
# This independent full verification can seed the build cache as well.
T=Path(__file__).parent
inputs=[T/'build_resident_intros.py',T/'capture_bout_intros.py',T/'resident_deflate.py',T/'resident_lz.py',T/'extract_playable_audio.py',T/'build_bout_intros.py']+[OUT/f'PF{i:02}.DAT' for i in range(14)]+[O/f'{i:02}.bin' for i in range(14)]
digest=hashlib.sha256(b''.join(hashlib.sha256(p.read_bytes()).digest() for p in inputs)).hexdigest()
(OUT/'resident-intro-cache.json').write_text(json.dumps(dict(inputs=digest,outputs=[hashlib.sha256((OUT/f'SC{68+i}.DAT').read_bytes()).hexdigest() for i in range(14)])))
