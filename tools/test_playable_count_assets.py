from pathlib import Path
import json,struct,re,sys
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
from resident_lz import unpack
# Decode the shared Mac/referee block embedded in every opponent package.
metadata=json.loads((O/'mac-animation.json').read_text())['poses'];rows=json.loads((O/'mac-descriptors.json').read_text());nm={l.split()[-1]:int(l.split()[0],16) for l in (O/'symbols.txt').read_text().splitlines() if len(l.split())>=3}
# LZ payload has sector padding: consume only its known token stream.
def length(b,size):
 at=0;n=0
 while n<size:
  flags=b[at];at+=1
  for bit in range(8):
   if n==size:return at
   if flags&(1<<bit):
    t=int.from_bytes(b[at:at+2],'little');at+=2;v=(t>>14)+3
    if v==6:v+=b[at];at+=1
    n+=v
   else:at+=1;n+=1
 return at
for i in range(14):
 b=(O/f'PF{i:02}.DAT').read_bytes();a=struct.unpack_from('<I',b,44)[0]-32768;size=b[20]*256;data=unpack(b[a:a+length(b[a:],size)],size)
 for k,m in enumerate(metadata):
  first,y,h=struct.unpack_from('<HBB',data,k*4);assert (y,h)==(m['origin'],m['height'])
  for j in range(h):
   row,x=rows[m['start']+j];address=data[first+j]|data[first+j+len(rows)]<<8
   assert address==nm['po_mac_row_'+str(row)]//2 and data[first+j+2*len(rows)]==x,(i,k,j)
print('PASS all 14 linked Mac/referee blocks,',len(metadata),'poses,',len(rows),'row descriptors')

gallery=json.loads((R/'default/gallery/manifest.json').read_text())['profiles']
for i,p in enumerate(gallery):
 a=p['anchor_bounds'];gallery_y=28+(176-(a[3]-a[1]))//2-a[1]
 b=(O/f'PF{i:02}.DAT').read_bytes();assert b[14]+gallery_y==183,(i,'incorrect NES vertical origin')
report=dict(passed=True,matches=14,mac_referee_poses=len(metadata),row_descriptors=len(rows),original_vertical_origins=True,linked_row_addresses_verified=True)
(O/'count-assets-validation.json').write_text(json.dumps(report,indent=2));print(report)
