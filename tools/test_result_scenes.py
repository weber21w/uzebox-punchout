"""Replay result patches against original ROM renderings and native TAS pixels."""
from pathlib import Path
import collections,json,struct
from build_result_scenes import card,pixels,R
import os,hashlib
O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/training-runtime'))
from PIL import Image

def patched(raw,slots):
 screen=bytearray(raw[1280:19840])
 for slot in slots:
  at=struct.unpack_from('<H',raw,272+slot*2)[0]
  for _ in range(1000):
   to,n,source=struct.unpack_from('<HBH',raw,at);at+=5
   if not n:break
   assert 1280<=to<19840 and to+n<=19840
   screen[to-1280:to-1280+n]=raw[source:source+n]
  else:raise AssertionError('unterminated patch')
 return screen

def decode(raw,screen):return bytes(raw[512+v+c*256] for v in screen for c in range(3))
checks=0
for resource,status in ((15,252),(16,250),(17,254),(18,253)):
 raw=(O/f'SC{resource-14}.DAT').read_bytes();assert raw[260:264]==b'RES1'
 for match in range(14):
  m,c=card(match,status)
  assert decode(raw,patched(raw,[match]))==pixels(m),(resource,match)
  checks+=1
 if resource in (16,18):continue
 for seconds,sub,round_number in ((0,0,1),(42,0,1),(59,1,2),(60,2,3),(137,3,2),(179,4,3),(180,5,3),(12,6,1)):
  slots=[0,14+seconds//60,24+seconds%60,84+sub,91+round_number]
  screen=patched(raw,slots);m,c=card(0,status)
  fraction=(0,25,48,61,82,97,99)[sub]
  for a,v in ((0x218d,seconds//60),(0x218f,seconds%60//10),(0x2190,seconds%10),(0x2192,fraction//10),(0x2193,fraction%10),(0x2196,round_number)):m.ppu[a]=v+1
  assert decode(raw,screen)==pixels(m),(resource,seconds,sub,round_number)
  at=struct.unpack_from('<H',raw,256)[0];assert struct.unpack_from('<H',raw,at)[0]==64;at+=2
  while True:
   to=struct.unpack_from('<H',raw,at)[0];at+=2
   if to==65532:break
   n,source=struct.unpack_from('<BH',raw,at);at+=3
   screen[to-1280:to-1280+n]=raw[source:source+n]
  c.call(0xbfd1);c.call(0xc24a)
  assert decode(raw,screen)==pixels(m),'prompt overwrote current result data'
  checks+=2
reference=R/'build/fidelity-reference/postbout'
geometry=None
if (reference/'frame-4100.png').exists():
 raw=(O/'SC3.DAT').read_bytes();actual=decode(raw,patched(raw,[0,14,66,84,92]))[:240*224]
 ref=list(Image.open(reference/'frame-4100.png').convert('RGB').crop((8,0,248,224)).getdata())
 pairs=collections.defaultdict(collections.Counter)
 for a,e in zip(ref,actual):pairs[a][e]+=1
 mapping={a:c.most_common(1)[0][0] for a,c in pairs.items()}
 geometry=sum(mapping[a]!=e for a,e in zip(ref,actual));assert geometry==0,geometry
 # RGB palette differs by platform; require a one-to-one color mapping.
 assert len(set(mapping.values()))==len(mapping)
report=dict(passed=True,rom_render_checks=checks,native_tas_pixel_differences=geometry,prompt_field=64,
 elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'results-validation.json').write_text(json.dumps(report,indent=2));print(report)
