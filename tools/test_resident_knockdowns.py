from packed_fight_pixels import pixels
"""Compare resident knockdown rows with the extracted source, across all poses."""
from pathlib import Path
import json,struct
O=Path(__file__).resolve().parents[1]/'default/playable';R=O.parents[1]
source=json.loads((O/'knockdown-poses.json').read_text());reports=json.loads((O/'assets-report.json').read_text());checks=0;matches=[]
for i,r in enumerate(reports):
 b=(O/f'PF{i:02}.DAT').read_bytes();assert bool(b[19])==r['resident_knockdown']
 if not b[19]:continue
 matches.append(i);h,ymin=b[12:14];start=struct.unpack_from('<I',b,32)[0]-32768;blue=216 if i<3 else 40 if i<7 else 160 if i<13 else 186
 palette=(R/f'default/resident/PO{i:02}.DAT').read_bytes()[8:24]
 def rgb(v):return ((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85)
 def color(v):return blue if v==blue else min(palette[1:],key=lambda c:sum((a-b)**2 for a,b in zip(rgb(c),rgb(v))))
 for sel,e in source[str(i)].items():
  p=b[64+int(sel)];assert p<48;off,n=struct.unpack_from('<HH',b,320+p*4);s=b[start+off:start+off+n];at=0;planes=[]
  for c in range(3):
   plane=[]
   while len(plane)<h:
    t=s[at];at+=1
    if t&128:
     d=s[at];at+=1
     for _ in range((t&127)+3):plane.append(plane[-d])
    else:plane+=s[at:at+t];at+=t
   for y in range(1,h):plane[y]=(plane[y]+plane[y-1])&255
   planes.append(plane)
  for y in range(h):
   ey=y+ymin-e['ymin'];x,row=e['rows'][ey] if 0<=ey<e['height'] else (64,[blue]*64)
   a=planes[0][y]|planes[1][y]<<8|(planes[2][y]&128)<<9
   expected={(x+r['center_shift']+j,color(v)) for j,v in enumerate(row) if v!=blue}
   actual={( (planes[2][y]&127)+j,v) for j,v in enumerate(pixels(b,a)) if v!=blue}
   assert actual==expected,(i,sel,y,sorted(actual^expected)[:8]);checks+=64
report=dict(passed=True,matches=matches,pixels=checks)
(O/'resident-knockdown-validation.json').write_text(json.dumps(report,indent=2));print(report)
