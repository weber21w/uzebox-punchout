"""Validate every scene payload, transitions, streamed music and cartridge CRC."""
from pathlib import Path
import json,struct,zlib
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
b=(O/'PUNCHOUT.UZE').read_bytes();scenes=json.loads((O/'scenes.json').read_text())
assert b[121*512+5]==len(scenes)
music={}
for i,entry in enumerate(scenes):
 raw=(O/f'SC{i}.DAT').read_bytes();assert raw[:4]==b'PSC2' and len(raw)==struct.unpack_from('<I',raw,4)[0]
 pixels=raw[1280:1280+232*80];assert len(pixels)==18560 and max(pixels)<entry.get('triples',256)<=256
 sector,count=struct.unpack_from('<HH',b,121*512+8+(14+i)*4)
 assert b[sector*512:(sector+count)*512]==raw
 audio,next_scene,song=struct.unpack_from('<HBB',raw,8)
 assert (audio,next_scene,song)==(entry['audio'],entry['next'],entry['song'])
 assert next_scene in range(7) or next_scene==113 or 14<=next_scene<14+len(scenes)
 if audio and i<68:
  from extract_playable_audio import extract,encode
  if song not in music:music[song]=extract(song)
  states,loop=music[song];expected=struct.pack('<5H',10,0,0,0,0)+encode(states,loop)+bytes(17)
  assert raw[audio:audio+len(expected)]==expected
 assert len(raw)<=(65024 if i<68 and i not in (8,9) else 131072)
 if i>=68:
  from capture_bout_intros import capture
  from extract_playable_audio import encode
  data=capture(i-68);first=data["frames"][0][0];expected=struct.pack("<5H",10,0,0,0,0)+encode(data["audio"][first:],None)+bytes(17)
  assert raw[audio:audio+len(expected)]==expected
for card in json.loads((O/'title-bouts.json').read_text()):
 resource=card['resource'];raw=(O/f'SC{resource-14}.DAT').read_bytes()
 sector,count=struct.unpack_from('<HH',b,121*512+8+resource*4)
 assert b[sector*512:(sector+count)*512]==raw and raw[10:12]==bytes((7,8))
 assert card['song']==8
# All ending cards use identical resident audio so decoder position can survive.
ending=[(O/f'SC{i-14}.DAT').read_bytes() for i in range(27,39)]
assert all(x[19968:]==ending[0][19968:] for x in ending)
size=struct.unpack_from('<I',b,8)[0];assert zlib.crc32(b[512:512+size])==struct.unpack_from('<I',b,334)[0]
assert size==json.loads((O/'budget.json').read_text())['flash']
print('PASS:',len(scenes),'screen dictionaries, transitions, scene music, ending continuity and cartridge CRC')
