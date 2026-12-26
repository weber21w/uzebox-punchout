"""Lossless entrance opponent assets referencing the live indexed4 fight atlas.

Host prototype only. Background animation, priority masking and video scheduling
are separate from this opponent-layer resource.
"""
from intro_atlas_reuse_probe import *
from pose_codec import pack
def source_rows(match):
 b=(P/f'PF{match:02}.DAT').read_bytes();h=b[12];w=b[18];palette=b[48:64]
 assert w==64,'shared row renderer expects 64-pixel fight rows'
 base=struct.unpack_from('<I',b,32)[0]-32768;rows={}
 for pose in range(struct.unpack_from('<H',b,10)[0]):
  off,n=struct.unpack_from('<HH',b,320+pose*4);src=b[base+off:base+off+n];at=0;planes=[]
  for channel in range(3):
   data=[]
   while len(data)<h:
    t=src[at];at+=1
    if t&128:
     dist=src[at];at+=1
     for _ in range((t&127)+3):data.append(data[-dist])
    else:data+=src[at:at+t];at+=t
   for i in range(1,h):data[i]=(data[i]+data[i-1])&255
   planes.append(data)
  for y in range(h):
   addr=planes[0][y]+256*planes[1][y]+((planes[2][y]>>7)<<16)
   if addr in rows:continue
   raw=b[addr-32768:addr-32768+32]
   values=np.array([[palette[v]+1 if v else 0 for byte in raw for v in (byte>>4,byte&15)]],dtype=np.uint16)
   (left,top),a=crop(values)
   if a.size:rows[addr]=(left,a)
 return b,palette,rows
def decode_descriptor(src,h):
 planes=[];at=0
 for channel in range(3):
  out=bytearray()
  while len(out)<h:
   token=src[at];at+=1
   if token&128:
    distance=src[at];at+=1
    for _ in range((token&127)+3):out.append(out[-distance])
   else:out+=src[at:at+token];at+=token
  assert len(out)==h
  for i in range(1,h):out[i]=(out[i]+out[i-1])&255
  planes.append(out)
 assert at==len(src)
 return list(zip(*planes))
def build(match):
 captured=pickle.loads(zlib.decompress((P/f'native-intro/{match:02}.bin').read_bytes()))
 existing,_=poses(match);fight,original_palette,rows=source_rows(match)
 frames=[];unique={};remaps={((0,0),)}
 for t,state in captured['frames'][:-1]:
  xy,a=enemy(state);k=key(a)
  if k not in unique:
   unique[k]=(len(unique),a)
   for origin,b in existing:
    remap=recolor_match(a,b)
    if remap is not None:remaps.add(tuple(sorted(remap.items())))
  frames.append((t,unique[k][0],xy[0]-8,xy[1]))
 variants=[]
 for remap in sorted(remaps):
  lut=np.arange(257,dtype=np.uint16)
  for src,dst in remap:lut[src]=dst
  mapping={key(lut[a]):(addr,left) for addr,(left,a) in rows.items()}
  variants.append((mapping,bytes(int(lut[c+1])-1 for c in original_palette)))
 pool=bytearray();extra={};records=[];reused=added=0
 dummy=struct.unpack_from('<I',fight,24)[0]
 for pid,a in unique.values():
  row_parts=[crop(row[None,:]) for row in a]
  mapping,palette=max(variants,key=lambda v:sum(key(row) in v[0] for xy,row in row_parts if row.size))
  palette=bytearray(palette)
  native_colors=set(map(int,np.unique(a)))-{0}
  used_indices={v for addr in rows for byte in fight[addr-32768:addr-32768+32] for v in (byte>>4,byte&15)}
  for color in sorted(native_colors):
   if color-1 in palette[1:]:continue
   index=next(i for i in range(1,16) if i not in used_indices)
   used_indices.add(index);palette[index]=color-1
  indices={color+1:i for i,color in enumerate(palette) if i};indices[0]=0
  descriptor=bytearray()
  for (x,y),row in row_parts:
   if not row.size:addr,xoff=dummy,0
   elif key(row) in mapping:
    addr,left=mapping[key(row)];xoff=x-left;reused+=1
   else:
    assert row.shape[1]<=64,(match,pid,'wide row',row.shape)
    values=[indices[int(v)] for v in row[0]];values+=([0]*(64-len(values)))
    raw=bytes(values[i]*16+values[i+1] for i in range(0,64,2))
    if raw not in extra:extra[raw]=64+len(pool);pool+=raw
    addr=extra[raw];xoff=x;added+=1
   assert -64<=xoff<64
   descriptor+=bytes([addr&255,(addr>>8)&255,(xoff&127)|((addr>>16)<<7)])
  packed=bytearray();height,width=a.shape
  for c in range(3):
   plane=descriptor[c::3]
   packed+=pack(bytes((v-(plane[i-1] if i else 0))&255 for i,v in enumerate(plane)))
  assert len(packed)<=448 and height<=151,(match,pid,'descriptor workspace bound')
  # Replay the actual packed three-plane descriptors and their referenced bytes.
  result=np.zeros_like(a)
  for y,(lo,hi,flags) in enumerate(decode_descriptor(packed,height)):
   addr=lo+256*hi+((flags>>7)<<16);xoff=(flags&127)-(128 if flags&64 else 0)
   raw=fight[addr-32768:addr-32768+32] if addr>=32768 else pool[addr-64:addr-64+32]
   assert len(raw)==32
   for i,v in enumerate(v for byte in raw for v in (byte>>4,byte&15)):
    if v:
     assert 0<=xoff+i<width,(match,pid,y,xoff,i,width)
     result[y,xoff+i]=palette[v]+1
  assert np.array_equal(result,a),(match,pid,'row replay')
  records.append(dict(width=width,height=height,palette=bytes(palette),data=bytes(packed)))
 # SPI addresses 64.. hold any additional indexed4 rows; fight stays at 32768.
 output=bytearray(64)+pool;directory=len(output);output+=bytes(len(records)*22)
 for pid,r in enumerate(records):
  at=len(output);output+=r['data']
  struct.pack_into('<BBHH16s',output,directory+pid*22,r['width'],r['height'],at,len(r['data']),r['palette'])
 timeline=len(output)
 for t,pid,x,y in frames:output+=struct.pack('<HBhh',t,pid,x,y)
 output[:4]=b'PIA0';struct.pack_into('<HHHHH',output,4,len(records),len(frames),directory,timeline,len(output))
 assert len(output)<32768
 (O/f'IA{match:02}.DAT').write_bytes(output)
 report=dict(match=match,frames=len(frames),poses=len(records),row_pool_bytes=len(pool),
             new_unique_rows=len(extra),shared_rows=reused,added_rows=added,
             descriptor_bytes=sum(len(r['data']) for r in records),directory_bytes=22*len(records),
             timeline_bytes=7*len(frames),resource_bytes=len(output),opponent_layer_exact=True,
             fight_sha256=hashlib.sha256(fight).hexdigest(),
             limitations=['Opponent layer only; background animation and original priority occlusion are not yet included.',
                         'No AVR integration or timing claim. Upper-screen rendering is still required.'])
 (O/f'{match:02}-shared.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report),flush=True);return report
if __name__=='__main__':
 reports=[build(int(m)) for m in sys.argv[1:] or [11,0,13]]
 (O/'shared-summary.json').write_text(json.dumps(reports,indent=2)+'\n')
