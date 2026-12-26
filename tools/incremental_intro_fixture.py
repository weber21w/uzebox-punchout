"""Storage and host oracle for the dirty-region timing experiment.

The AVR does not yet calculate damage/latch metadata. This fixture supplies it.
"""
from pathlib import Path
import sys,json,struct,pickle,zlib,bisect
W=Path(__file__).resolve().parent;R=W.parent if W.name=='tools' else Path('C:/uzebox-master/demos/PunchOut')
sys.path.insert(0,str(R/'tools'))
import capture_bout_intros as ci
from native_intro_prototype import restore
from native_intro_layout import allocate
P=R/'default/playable/native-intro'
def fixture(match):
 capture=pickle.loads(zlib.decompress((P/f'{match:02}.bin').read_bytes()))
 assert all(state[2340]==0 for t,state in capture['frames'][:-1]),'vertical scroll needs generic renderer'
 reference=ci.capture(match)['frames'][:-1];times=[t for t,raw in reference]
 frames=[reference[bisect.bisect_right(times,t)-1][1] for t,state in capture['frames'][:-1]]
 colors=sorted({raw[i:i+3] for raw in frames for i in range(0,len(raw),3)})
 assert len(colors)<=256,(match,'global palette',len(colors))
 mapping={v:i for i,v in enumerate(colors)}
 palette=bytes(colors[i][c] if i<len(colors) else 255 for c in range(3) for i in range(256))
 bounds=[]
 for y in range(232):
  lo=80;hi=0;margins=set()
  for raw in frames:
   row=raw[y*240:(y+1)*240];margins.add(row[0])
   xs=[x for x in range(80) if row[x*3:x*3+3]!=bytes([row[0]])*3]
   if xs:lo=min(lo,xs[0]);hi=max(hi,xs[-1]+1)
  assert len(margins)==1,(match,y,'changing margin needs runtime handling')
  if lo>=hi:lo,hi=0,1
  bounds.append((lo,hi,margins.pop()))
 report=json.loads((P/f'{match:02}-prototype.json').read_text())
 costs=report['costs'];costs['framebuffer']=sum(hi-lo for lo,hi,c in bounds)
 costs['row_commands']=464;del costs['palette']
 old=(P/f'PI{match:02}.DAT').read_bytes();prior=json.loads((P/f'{match:02}-layout.json').read_text())['ranges']
 # Bank directory -> 16 pages, each with prefix count and 16-bit membership.
 # Packed values follow the pages; rank(bitmap,tile) finds the two-byte entry.
 a,b=prior['lookup'];banks={}
 for key,value in struct.iter_unpack('<HH',old[a:b]):banks.setdefault(key>>8,{})[key&255]=value
 lookup=bytearray([len(banks)])+bytearray(3*len(banks))
 for i,(bank,entries) in enumerate(sorted(banks.items())):
  struct.pack_into('<BH',lookup,1+i*3,bank,len(lookup));prefix=0
  for page in range(16):
   mask=sum(1<<(tile&15) for tile in entries if tile>>4==page)
   lookup+=struct.pack('<BH',prefix,mask);prefix+=mask.bit_count()
  lookup+=b''.join(struct.pack('<H',value) for tile,value in sorted(entries.items()))
 costs['lookup']=len(lookup)
 for i,(bank,entries) in enumerate(sorted(banks.items())):
  directory_bank,page=struct.unpack_from('<BH',lookup,1+i*3)
  assert directory_bank==bank
  for tile,value in entries.items():
   prefix,mask=struct.unpack_from('<BH',lookup,page+(tile>>4)*3)
   assert mask&(1<<(tile&15))
   rank=prefix+(mask&((1<<(tile&15))-1)).bit_count()
   assert struct.unpack_from('<H',lookup,page+48+rank*2)[0]==value
 layout=allocate(report);ranges=layout['ranges']
 image=bytearray(131072)
 for key,(a,b) in ranges.items():
  if key in ('header','framebuffer','row_commands','lookup'):continue
  x,z=prior[key];assert b-a==z-x;image[a:b]=old[x:z]
 a,b=ranges['lookup'];image[a:b]=lookup
 keys=('patterns','lookup','timing','audio','state_stream','state_buffer','decoder_history','framebuffer','palette','row_commands','fight')
 image[:64]=b'PNI2'+b''.join(struct.pack('<I',ranges[k][0] if k in ranges else 0) for k in keys)+old[48:64]
 commands=bytearray();destination=ranges['framebuffer'][0]
 for y,(lo,hi,color) in enumerate(bounds):
  commands+=struct.pack('<HBBB',destination,lo,hi-lo,color)
  pixels=bytes(mapping[frames[0][y*240+x*3:y*240+x*3+3]] for x in range(lo,hi))
  image[destination:destination+len(pixels)]=pixels;destination+=len(pixels)
 return dict(image=bytes(image),commands=bytes(commands),palette=palette,frames=frames,
             capture=capture,ranges=ranges,bounds=bounds,layout=layout,colors=len(colors))
def damage(old,new,state):
 out=bytearray();high=0;rows=triplets=0
 regs=state[-9:];oam=state[2048:2304]
 for y in range(232):
  changed=[x for x in range(80) if old[y*240+x*3:y*240+x*3+3]!=new[y*240+x*3:y*240+x*3+3]]
  lo,hi=(changed[0],changed[-1]+1) if changed else (0,0)
  rows+=bool(changed);triplets+=hi-lo
  reg=2 if y>oam[0] and not regs[5] else 0
  scroll=regs[reg]+256*regs[reg+1];wy=y+regs[4]
  first=(lo*3+(scroll&7)+8)>>3;clip_high=high
  for col in range(33):
   if col==first:clip_high=high
   wx=(scroll>>3)+col;tile=state[((wx>>5)&1)*1024+(wy>>3)*32+(wx&31)]
   if tile in (253,254):high=tile-253
  out+=bytes([lo|(clip_high<<7),hi])
 return bytes(out),rows,triplets
if __name__=='__main__':
 reports=[]
 for match in map(int,sys.argv[1:] or [11]):
  try:
   f=fixture(match);report=dict(match=match,layout=f['layout'],colors=f['colors'],lookup_exact=True,fits=True)
  except AssertionError as e:report=dict(match=match,fits=False,reason=str(e))
  reports.append(report);print(json.dumps(report),flush=True)
 output=R/'default/native-incremental-prototype' if W.name=='tools' else W
 output.mkdir(parents=True,exist_ok=True)
 (output/'incremental-storage.json').write_text(json.dumps(reports,indent=2)+'\n')
