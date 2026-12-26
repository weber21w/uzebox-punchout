"""Lossless, independently decodable upper-overlay row fragments (host probe)."""
from pathlib import Path
import sys,json,pickle,zlib,struct,bisect,hashlib
import numpy as np
W=Path(__file__).resolve().parent
R=W.parent if W.name=='tools' else Path('C:/uzebox-master/demos/PunchOut')
sys.path.insert(0,str(R/'tools'))
import shared_intro_background_probe as bg
from pose_codec import pack
from resident_lz import _convert,unpack
from resident_deflate import pack as deflate
O=R/'default/upper-strip-prototype' if W.name=='tools' else W/'upper-strip-assets'
O.mkdir(exist_ok=True)

def decode(data):
 out=bytearray();at=0
 while at<len(data):
  token=data[at];at+=1
  if token&128:
   distance=data[at];at+=1
   for _ in range((token&127)+3):out.append(out[-distance])
  else:out+=data[at:at+token];at+=token
 return bytes(out)

def analyze(match):
 native_path=bg.P/f'native-intro/{match:02}.bin'
 digest=hashlib.sha256(native_path.read_bytes()).hexdigest()
 cached=O/f'{match:02}-layers.bin';stamp=O/f'{match:02}-layers.sha256'
 if cached.exists() and stamp.exists() and stamp.read_text()==digest:
  frames=pickle.loads(zlib.decompress(cached.read_bytes()))
 else:
  native=pickle.loads(zlib.decompress((bg.P/f'native-intro/{match:02}.bin').read_bytes()))
  frames=[]
  for t,state in native['frames'][:-1]:
   background,mask=bg.background(state);full,priority=bg.composite_and_priority(state,background,mask)
   frames.append((t,background[:80,8:248].tobytes(),full[:80,8:248].tobytes()))
  cached.write_bytes(zlib.compress(pickle.dumps(frames)))
  stamp.write_text(digest)
 reference=bg.ci.capture(match)['frames'][:-1];times=[t for t,raw in reference]
 for t,background,full in frames:
  assert full==reference[bisect.bisect_right(times,t)-1][1][:80*240],(match,t,'original upper pixels')
 colors=sorted({raw[i:i+3] for t,b,f in frames for raw in (b,f) for i in range(0,len(raw),3)})
 assert len(colors)<=256
 lookup={v:i for i,v in enumerate(colors)};pool={b'':0};commands=[];copies=[]
 previous=[(0,0)]*80;row_lengths=[0]
 for t,background,full in frames:
  frame=bytearray();restored=bytearray(background);changed=0
  for y in range(80):
   start=y*240;different=[x for x in range(80) if full[start+x*3:start+x*3+3]!=background[start+x*3:start+x*3+3]]
   lo=min(different) if different else 0;hi=max(different)+1 if different else 0
   row=bytes(lookup[full[start+x*3:start+x*3+3]] for x in range(lo,hi))
   if row not in pool:pool[row]=len(pool);row_lengths.append(len(row))
   index=pool[row];frame+=struct.pack('<BH',lo,index)
   restored[start+lo*3:start+hi*3]=b''.join(colors[v] for v in row)
   if previous[y]!=(lo,index):
    oldlo,oldindex=previous[y];oldlen=row_lengths[oldindex]
    changed+=oldlen+len(row)
   previous[y]=(lo,index)
  assert restored==full
  commands.append((t,bytes(frame)));copies.append(changed)
 rows=list(pool);packed_rows=[pack(row) if row else b'' for row in rows]
 # Raw fragments can share substrings and suffixes without any decoder.
 # Record absolute offsets only after construction, because either end grows.
 shared=b''
 for row in sorted(rows,key=lambda r:(-len(r),r)):
  if row in shared:continue
  right=next((n for n in range(min(len(row),len(shared)),0,-1) if shared[-n:]==row[:n]),0)
  left=next((n for n in range(min(len(row),len(shared)),0,-1) if row[-n:]==shared[:n]),0)
  shared=shared+row[right:] if right>=left else row[:len(row)-left]+shared
 addresses=[shared.find(row) for row in rows]
 assert all(a>=0 and shared[a:a+len(row)]==row for a,row in zip(addresses,rows))
 (O/f'US{match:02}.DAT').write_bytes(shared)
 assert all(decode(p)==r for p,r in zip(packed_rows,rows))
 # Each row is separately decodable, so arbitrary timeline order is possible.
 directory=bytearray();data=bytearray()
 for row,packed in zip(rows,packed_rows):
  directory+=struct.pack('<HBB',len(data),len(packed),len(row));data+=packed
 assert len(data)<65536
 # Sparse row commands: time u16; repeated y, x, rowID; 255 terminator.
 timeline=bytearray();last=bytes(240)
 for t,command in commands:
  if command==last:continue
  timeline+=struct.pack('<H',t)
  for y in range(80):
   if command[y*3:y*3+3]!=last[y*3:y*3+3]:timeline+=bytes([y])+command[y*3:y*3+3]
  timeline.append(255);last=command
 variants=[]
 for bits in range(9,13):
  compressed=_convert(deflate(timeline,bits));assert unpack(compressed,len(timeline))==timeline
  variants.append((len(compressed)+(1<<bits),bits,compressed))
 _,bits,compressed=min(variants,key=lambda v:v[0])
 (O/f'UR{match:02}.DAT').write_bytes(directory+data)
 (O/f'UT{match:02}.LZ').write_bytes(compressed)
 # Read the actual serialized files back, expand their sparse timeline, and
 # reconstruct every captured upper image without using the source row pool.
 saved=(O/f'UR{match:02}.DAT').read_bytes()
 wire=unpack((O/f'UT{match:02}.LZ').read_bytes(),len(timeline))
 current=bytearray(240);at=0;verified=0
 for t,background,full in frames:
  if at<len(wire) and struct.unpack_from('<H',wire,at)[0]==t:
   at+=2
   while wire[at]!=255:
    y=wire[at];at+=1;current[y*3:y*3+3]=wire[at:at+3];at+=3
   at+=1
  restored=bytearray(background)
  for y in range(80):
   x,index=struct.unpack_from('<BH',current,y*3)
   offset,n,length=struct.unpack_from('<HBB',saved,index*4)
   row=decode(saved[len(directory)+offset:len(directory)+offset+n])
   assert len(row)==length
   restored[y*240+x*3:y*240+(x+length)*3]=b''.join(colors[v] for v in row)
  assert restored==full,(match,t,'serialized replay')
  verified+=len(full)
 assert at==len(wire)
 result=dict(match=match,frames=len(frames),palette_colors=len(colors),distinct_rows=len(rows),
  raw_rows=sum(map(len,rows)),packed_rows=len(data),row_directory=len(directory),
  shared_raw_rows=len(shared),
  timeline_raw=len(timeline),timeline_compressed=len(compressed),history=1<<bits,
  overlay_storage=len(directory)+len(data)+len(compressed)+(1<<bits),
  upper_framebuffer=6400,palette_bytes=768,all_frames_exact=True,
  serialized_replay_pixel_bytes=verified,capture_sha256=digest,
  fragment_write_bytes=dict(maximum=max(copies),total=sum(copies),per_frame=copies),
  limitations=['Host prototype only; flash and AVR preparation time unmeasured.',
   'Write counts omit reading row data, restoration data, and background animation updates.',
   'Storage excludes the shared fight/intro assets, background data, and upper framebuffer.'])
 (O/f'{match:02}-strips.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:v for k,v in result.items() if k!='fragment_write_bytes'}),flush=True)
 print('Maximum fragment writes',max(copies),flush=True)
for match in map(int,sys.argv[1:] or [11]):analyze(match)
