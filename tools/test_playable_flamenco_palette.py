from packed_fight_pixels import pixels
"""Validate Flamenco's packed fighting pixels against original indexed art."""
from pathlib import Path
import json,struct
from PIL import Image
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
rom=read_ines(R/'assets/punchout.nes');gallery=json.loads((R/'default/gallery/manifest.json').read_text())['profiles'];reports=json.loads((O/'assets-report.json').read_text());checks=changed=0
for match in (3,10):
 raw=(O/f'PF{match:02}.DAT').read_bytes();source=(R/f'default/gallery/PO{match:02}.DAT').read_bytes();resident=(R/f'default/resident/PO{match:02}.DAT').read_bytes();sq=struct.unpack_from('<I',resident,56)[0]
 frames={}
 for n,meta in enumerate(gallery[match]['poses']):frames.setdefault(struct.unpack_from('<H',resident,sq+4*n)[0],source[1024+n*18944:512+n*18944+18656])
 # FCEUX live palette at field 1799, after each Flamenco's entrance.
 pal=list(read_fight_profiles(rom.prg)[match].masked[16:32]);pal[13:15]=[0x26,0x30];pal=[rgb_to_uzebox332(NES_RGB[v]) for v in pal]
 h,ymin=raw[12:14];w=raw[18];start=struct.unpack_from('<I',raw,32)[0]-32768;seen=set();preview=Image.new('RGB',(192,216),(0,182,0))
 for sel,source_pose in reports[match]['source_pose_by_selector'].items():
  if source_pose not in frames:continue # Resident fall art is validated against the down source separately.
  pose=raw[64+int(sel)]
  if pose in seen:continue
  seen.add(pose);offset,n=struct.unpack_from('<HH',raw,320+pose*4);stream=raw[start+offset:start+offset+n];at=0;planes=[]
  for channel in range(3):
   plane=bytearray()
   while len(plane)<h:
    token=stream[at];at+=1
    if token&128:
     distance=stream[at];at+=1
     for _ in range((token&127)+3):plane.append(plane[-distance])
    else:plane+=stream[at:at+token];at+=token
   for y in range(1,h):plane[y]=(plane[y]+plane[y-1])&255
   planes.append(plane)
  bitmap=frames[source_pose];blue=40 if match==3 else 160
  for y in range(h):
   address=planes[0][y]|planes[1][y]<<8|(planes[2][y]&128)<<9;x=(planes[2][y]&127)-reports[match]['center_shift']
   for dx,value in enumerate(pixels(raw,address,w)):
    gx=x+dx-4;gy=y+ymin;v=0
    if 0<=gx<168 and 28<=gy<204:
     ix=gy*168+gx;v=(bitmap[ix//2]>>(4 if ix%2==0 else 0))&15
    assert value==(pal[v] if v else blue),(match,sel,y,dx,value,v);checks+=1
    if v in (13,14):changed+=1
    if int(sel)==0 and 0<=x+dx<192 and gy<216:preview.putpixel((x+dx,gy),((value&7)*255//7,((value>>3)&7)*255//7,(value>>6)*85))
 preview.resize((384,432),Image.Resampling.NEAREST).save(O/f'flamenco-fixed-{match}.png')
assert changed>0
report=dict(passed=True,pixels=checks,entrance_palette_pixels_corrected=changed,opponents=[3,10],reference='FCEUX original ROM, live $3F1D/$3F1E = $26/$30 at field 1799 in both bouts')
(O/'flamenco-palette-validation.json').write_text(json.dumps(report,indent=2));print(report)
