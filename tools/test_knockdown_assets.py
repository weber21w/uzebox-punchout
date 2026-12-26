"""Verify every knockdown descriptor and safe in-place vertical clipping."""
from pathlib import Path
import json,struct
O=Path(__file__).resolve().parents[1]/'default/playable'
checks=0
for report in json.loads((O/'knockdown-assets.json').read_text()):
 i=report['match'];raw=(O/f'KD{i:02}.DAT').read_bytes();normal=(O/f'PF{i:02}.DAT').read_bytes();h=raw[12]
 assert raw[36:44]==normal[36:44] and raw[13]+raw[14]==normal[13]+normal[14]
 assert len(raw)<=json.loads((O/'assets-report.json').read_text())[i]['graphics_bytes']
 start=struct.unpack_from('<I',raw,32)[0]
 for selector in report['selectors']:
  pose=raw[64+selector];offset,n=struct.unpack_from('<HH',raw,320+4*pose);stream=raw[start+offset:start+offset+n];at=0;decoded=bytearray(h*3)
  for c in range(3):
   plane=bytearray()
   while len(plane)<h:
    token=stream[at];at+=1
    if token&128:
     distance=stream[at];at+=1
     for _ in range((token&127)+3):plane.append(plane[-distance])
    else:plane+=stream[at:at+token];at+=token
   assert len(plane)==h
   previous=0
   for y,v in enumerate(plane):previous=(previous+v)&255;decoded[y*3+c]=previous
  assert at==len(stream)
  for y in range(h):
   address=decoded[y*3]|decoded[y*3+1]<<8;assert 512<=address and address+64<=start
  # Mirror only command-buffer addresses, across the complete upward travel.
  for top in range(-80,100):
   skip=min(h,max(0,81-top));visible=h-skip;origin=max(81,top);scratch=bytearray(1064);scratch[:visible*3]=decoded[skip*3:]
   for row in range(232,80,-1):
    sy=row-origin;dest=(row-81)*7
    if 0<=sy<visible:assert scratch[sy*3:sy*3+3]==decoded[(sy+skip)*3:(sy+skip+1)*3]
    scratch[dest:dest+7]=bytes(7)
   checks+=1
print('PASS',checks,'pose/clipping cases; overlay tables/audio and source addresses preserved')
