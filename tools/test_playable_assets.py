from packed_fight_pixels import pixels
from pathlib import Path
import json,struct,re,zlib,csv
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
gallery=json.loads((R/'default/gallery/manifest.json').read_text())['profiles']
profiles=json.loads((R/'default/realtime/manifest.json').read_text())['profiles']
asset_report=json.loads((O/'assets-report.json').read_text())
def descriptors(b,pose,height):
 base=struct.unpack_from('<I',b,32)[0]-32768;at,n=struct.unpack_from('<HH',b,320+pose*4)
 source=b[base+at:base+at+n];out=bytearray(height*3);i=0
 for channel in range(3):
  plane=bytearray()
  while len(plane)<height:
   token=source[i];i+=1
   if token&128:
    distance=source[i];i+=1;assert 0<distance<=len(plane)
    for _ in range((token&127)+3):plane.append(plane[-distance])
   else:assert token;plane+=source[i:i+token];i+=token
  assert len(plane)==height
  for j in range(1,len(plane)):plane[j]=(plane[j]+plane[j-1])&255
  out[channel::3]=plane
 assert i==len(source)
 return out
maps=(O/'table_maps.h').read_text();tables=bytes(256)+(O/'tables.bin').read_bytes()
def values(name):return [int(v) for v in re.search(r'\b'+name+r'\[\].*?\{(.*?)\}',maps)[1].split(',') if v.strip()]
flash=bytes(values('flash_tables'));fm=values('flash_map');checks=0
for j in range(0,len(fm)-3,3):
 lo,hi,at=fm[j:j+3];assert flash[at:at+hi-lo]==tables[lo:hi]
for i,p in enumerate(profiles):
 old=(R/'default/realtime'/p['file']).read_bytes();new=(O/f'PF{i:02}.DAT').read_bytes()
 assert len(new)<=131072 and len(new)%512==0
 from test_playable_count_assets import length
 from resident_lz import unpack
 common_at=struct.unpack_from('<I',new,44)[0]-32768;size=new[20]*256
 common=unpack(new[common_at:common_at+length(new[common_at:],size)],size)
 audio=(O/'audio.bin').read_bytes();audio=audio[:struct.unpack_from('<H',audio,6)[0]]
 from extract_playable_audio import encode
 victory=(O/'audio-6.raw').read_bytes()[:46*14];audio+=encode([victory[a:a+14] for a in range(0,len(victory),14)],None)
 audio=audio[:8]+bytes(2)+audio[10:]
 audio_at=struct.unpack_from('<I',new,36)[0];assert audio_at==24576 and common[audio_at:audio_at+len(audio)]==audio
 effects=(O/'effects.bin').read_bytes();assert common[12288:12288+len(effects)]==effects

 resident=(R/f'default/resident/PO{i:02}.DAT').read_bytes();sq=struct.unpack_from('<I',resident,56)[0]
 mapping={}
 for j,meta in enumerate(gallery[i]['poses']):mapping.setdefault(meta['selector'],struct.unpack_from('<H',resident,sq+j*4)[0])
 assert all(new[64+s]!=255 for s in {1:[70],8:[80],12:[26,72]}.get(i,[])), 'supplemental punch missing'
 assert all(new[64+m['selector']]!=255 for m in gallery[i]['poses'] if m.get('frame_code') in (5,6,7,8,13,14,15,16)), (i,'missing block/hurt pose')
 mapping={int(k):v for k,v in asset_report[i]['source_pose_by_selector'].items() if v<p['poses']}
 for selector,original in mapping.items():
  pose=new[64+selector];assert pose<struct.unpack_from('<H',new,10)[0]
  desc=descriptors(new,pose,new[12])
  for y in range(p['height']):
   oa,ox=struct.unpack_from('<HB',old,512+(original*p['height']+y)*3)
   na,nx=struct.unpack_from('<HB',desc,(y+p['ymin']-new[13])*3);na|=(nx&128)<<9;nx&=127
   assert ox+asset_report[i]["center_shift"]==nx,(i,selector,y)
   # Flamenco changes palettes after his entrance; the dedicated ROM palette
   # regression checks his fight colors instead of the legacy gallery RGB.
   if i not in (3,10):assert old[oa*8:oa*8+p['width']]==pixels(new,na,p['width']),(i,selector,y)
   checks+=1
 trace=O/'gameplay-trace'/f'final-{i}.csv'
 if trace.exists():
  frames=list(csv.DictReader(trace.open()))
  for now,previous in zip(frames[1:],frames):
   if int(now['health'])<int(previous['health']):
    assert new[64+int(now['render'])]!=255,(i,'invisible contact',now)
 at=struct.unpack_from('<I',new,28)[0]-32768;v=[]
 while True:
  segment=struct.unpack_from('<HHH',new,at);at+=6;v.extend(segment)
  if segment==(0,0,0):break
  assert 0<segment[0]<segment[1]<=len(tables)
 for j in range(0,len(v)-3,3):
  lo,hi,at=v[j:j+3];at=at*8-32768;assert new[at:at+hi-lo]==tables[lo:hi]
b=(O/'PUNCHOUT.UZE').read_bytes();n=struct.unpack_from('<I',b,8)[0]
assert n<=61440 and zlib.crc32(b[512:512+n])==struct.unpack_from('<I',b,334)[0]
assert b[121*512:121*512+4]==b'PFB1'
for i in range(14):
 sector,count=struct.unpack_from('<HH',b,121*512+8+i*4)
 assert b[sector*512:(sector+count)*512]==(O/f'PF{i:02}.DAT').read_bytes()
report=dict(passed=True,matches=14,source_rows_checked=checks,spi_capacity=131072,package_crc=True,table_relocation=True)
(O/'asset-validation.json').write_text(json.dumps(report,indent=2));print(report)

