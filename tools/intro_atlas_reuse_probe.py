"""Audit exact entrance-opponent reuse of existing indexed4 fight artwork."""
from pathlib import Path
import sys,json,pickle,zlib,struct,hashlib
import numpy as np
W=Path(__file__).resolve().parent;R=W.parent if W.name=='tools' else Path('C:/uzebox-master/demos/PunchOut')
sys.path.insert(0,str(R/'tools'))
import capture_bout_intros as ci
O=R/'default/shared-intro-assets' if W.name=='tools' else W/'intro-atlas-prototype';O.mkdir(parents=True,exist_ok=True)
P=R/'default/playable'
def crop(a):
 ys,xs=np.nonzero(a)
 if not len(xs):return (0,0),a[:0,:0]
 x,y=int(xs.min()),int(ys.min())
 return (x,y),a[y:int(ys.max())+1,x:int(xs.max())+1].copy()
def key(a):return (a.shape,a.tobytes())
def recolor_match(a,b):
 if a.shape!=b.shape or np.any((a==0)!=(b==0)):return None
 mapping={}
 for src in np.unique(b):
  values=np.unique(a[b==src])
  if len(values)!=1:return None
  mapping[int(src)]=int(values[0])
 return mapping
def enemy(state):
 oam=state[2048:2304];regs=state[-9:];height=regs[8]
 palette=[ci.rgb_to_uzebox332(ci.NES_RGB[v&63])+1 for v in state[2320:2336]]
 out=np.zeros((248,272),dtype=np.uint16)
 for off in range(252,11,-4):
  sy,tile,attr,sx=oam[off:off+4];sy+=1
  if sy>=232:continue
  bank=(regs[6] if height==16 and tile&1 else regs[7])&31
  first=tile&254 if height==16 else tile
  for dy in range(height):
   row=height-1-dy if attr&128 else dy
   bits=ci.pattern(bank,first+row//8,row%8)
   if attr&64:bits=bits[::-1]
   for dx,v in enumerate(bits):
    if v:out[sy+dy,sx+dx]=palette[(attr&3)*4+v]
 return crop(out)
def poses(match):
 b=(P/f'PF{match:02}.DAT').read_bytes();h=b[12];w=b[18];palette=b[48:64]
 desc=struct.unpack_from('<I',b,32)[0]-32768;result=[];rows=set()
 for pose in range(struct.unpack_from('<H',b,10)[0]):
  off,n=struct.unpack_from('<HH',b,320+pose*4);src=b[desc+off:desc+off+n];at=0;planes=[]
  for channel in range(3):
   values=bytearray()
   while len(values)<h:
    token=src[at];at+=1
    if token&128:
     distance=src[at];at+=1
     for _ in range((token&127)+3):values.append(values[-distance])
    else:values+=src[at:at+token];at+=token
   assert len(values)==h
   for i in range(1,h):values[i]=(values[i]+values[i-1])&255
   planes.append(values)
  assert at==len(src)
  image=np.zeros((h,272),dtype=np.uint16)
  for y in range(h):
   addr=planes[0][y]+256*planes[1][y]+((planes[2][y]>>7)<<16)
   x=planes[2][y]&127
   data=b[addr-32768:addr-32768+w//2];assert len(data)==w//2
   colors=[palette[v]+1 if v else 0 for byte in data for v in (byte>>4,byte&15)]
   image[y,x:x+w]=colors
   _,row=crop(np.array([colors],dtype=np.uint16))
   if row.size:rows.add(key(row))
  result.append(crop(image))
 return result,rows
def analyze(match):
 captured=pickle.loads(zlib.decompress((P/f'native-intro/{match:02}.bin').read_bytes()))
 existing,rows=poses(match);mapping={key(a):i for i,(xy,a) in enumerate(existing)}
 shapes={};schedule=[];reused_rows=all_rows=0;arrays={}
 for timestamp,state in captured['frames'][:-1]:
  xy,a=enemy(state);k=key(a)
  if k not in shapes:
   options=[(i,m) for i,(origin,b) in enumerate(existing) if (m:=recolor_match(a,b)) is not None]
   shapes[k]=dict(id=len(shapes),width=a.shape[1],height=a.shape[0],fight_pose=mapping.get(k),
                 recolored_fight_pose=options[0][0] if options else None,
                 color_map=options[0][1] if options else None)
   arrays[k]=a
  schedule.append(dict(field=timestamp,x=xy[0]-8,y=xy[1],pose=shapes[k]['id']))
  for row in a:
   _,cropped=crop(row[None,:])
   if cropped.size:all_rows+=1;reused_rows+=key(cropped) in rows
 recolored_rows=0;new_rows=set();remaps={tuple(sorted(v['color_map'].items())) for v in shapes.values() if v['color_map']}
 available=set(rows)
 for remap in remaps:
  lut=np.arange(257,dtype=np.uint16)
  for src,dst in remap:lut[src]=dst
  for origin,a in existing:
   for row in lut[a]:
    _,cropped=crop(row[None,:])
    if cropped.size:available.add(key(cropped))
 for k,a in arrays.items():
  for row in a:
   _,cropped=crop(row[None,:])
   if cropped.size:
    if key(cropped) in available:recolored_rows+=1
    else:new_rows.add(key(cropped))
 report=dict(match=match,frames=len(schedule),unique_entrance_poses=len(shapes),
             exact_fight_poses=sum(v['fight_pose'] is not None for v in shapes.values()),
             recolored_fight_poses=sum(v['recolored_fight_pose'] is not None for v in shapes.values()),
             recolored_rows_in_unique_poses=recolored_rows,new_unique_rows=len(new_rows),
             new_row_payload_bytes=sum((shape[1]+1)//2 for shape,data in new_rows),
             exact_frames=sum(shapes[k]['fight_pose'] is not None for k,a in arrays.items()
                              for f in schedule if f['pose']==shapes[k]['id']),
             rows_reused=reused_rows,total_visible_rows=all_rows,poses=list(shapes.values()),timeline=schedule)
 (O/f'{match:02}-reuse.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({k:v for k,v in report.items() if k not in ('poses','timeline')}),flush=True)
 return report
if __name__=='__main__':
 reports=[analyze(int(m)) for m in sys.argv[1:] or [11,0,13]]
 (O/'reuse-summary.json').write_text(json.dumps([{k:v for k,v in r.items() if k not in ('poses','timeline')} for r in reports],indent=2)+'\n')
