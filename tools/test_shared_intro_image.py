"""Replay a complete PIA1 SPI image against the existing original RGB captures."""
from build_shared_intro_atlas import *
from resident_lz import unpack
import bisect
def decode(src):
 out=bytearray();at=0
 while at<len(src):
  token=src[at];at+=1
  if token&128:
   distance=src[at];at+=1
   for _ in range((token&127)+3):out.append(out[-distance])
  else:out+=src[at:at+token];at+=token
 return out
def validate(match):
 image=(O/f'SI{match:02}.DAT').read_bytes();assert len(image)==131072 and image[:4]==b'PIA1'
 poses,frames,directory,timeline,length=struct.unpack_from('<5H',image,4)
 fb_at,stream_at,history_at,pal_at,rows_at,priority_at,audio_at,priority_timeline=struct.unpack_from('<8I',image,16)
 raw_size,history,masks,reserved,packed_size,fb_size,first,last=struct.unpack_from('<IHBBHHHH',image,48)
 stream=unpack(image[stream_at:stream_at+packed_size],raw_size)
 palette=image[pal_at:pal_at+768];rows=list(struct.iter_unpack('<HBBB',image[rows_at:rows_at+1160]))
 framebuffer=bytearray(image[fb_at:fb_at+fb_size]);floor=rows[-1][3]
 decoded_poses=[]
 for p in range(poses):
  w,h,at,n,colors=struct.unpack_from('<BBHH16s',image,directory+p*22)
  a=np.zeros((h,w),dtype=np.uint16)
  for y,(lo,hi,flags) in enumerate(decode_descriptor(image[at:at+n],h)):
   addr=lo+256*hi+((flags>>7)<<16);x=(flags&127)-(128 if flags&64 else 0)
   for dx,v in enumerate(v for byte in image[addr:addr+32] for v in (byte>>4,byte&15)):
    if v:a[y,x+dx]=colors[v]+1
  decoded_poses.append(a)
 decoded_masks=[]
 for i in range(masks):
  at,n=struct.unpack_from('<HH',image,priority_at+i*4)
  data=decode(image[priority_at+at:priority_at+at+n]);w,h=data[:2]
  mask=np.unpackbits(np.frombuffer(data[2:],dtype=np.uint8).reshape(h,(w+7)//8),axis=1)[:,:w]
  decoded_masks.append(mask)
 ref=ci.capture(match)['frames'][:-1];times=[t for t,raw in ref];cursor=0;updates=0
 for frame in range(frames):
  t,p,x,y=struct.unpack_from('<HBhh',image,timeline+frame*7)
  while struct.unpack_from('<H',stream,cursor)[0]<=t:
   event=struct.unpack_from('<H',stream,cursor)[0];cursor+=2;previous=0
   assert stream[cursor]!=255,'premature end'
   while stream[cursor]:
    n,delta=struct.unpack_from('<BH',stream,cursor);cursor+=3;dst=(previous+delta)&65535
    framebuffer[dst:dst+n]=stream[cursor:cursor+n];cursor+=n;previous=dst+n
   cursor+=1;updates+=1
  bg=bytearray()
  for addr,left,count,color in rows:
   bg+=bytes([color])*(left*3)
   for index in framebuffer[addr-fb_at:addr-fb_at+count]:bg+=bytes([palette[index],palette[256+index],palette[512+index]])
   bg+=bytes([color])*((80-left-count)*3)
  output=np.frombuffer(bg,dtype=np.uint8).reshape(232,240)
  a=decoded_poses[p];pri=decoded_masks[image[priority_timeline+frame]];assert pri.shape==a.shape
  x0=max(0,x);y0=max(0,y);x1=min(240,x+a.shape[1]);y1=min(232,y+a.shape[0])
  if x0<x1 and y0<y1:
   sprite=a[y0-y:y1-y,x0-x:x1-x];priority=pri[y0-y:y1-y,x0-x:x1-x]
   region=output[y0:y1,x0:x1];visible=(sprite!=0)&~((priority!=0)&(region!=floor))
   region[visible]=(sprite[visible]-1).astype(np.uint8)
  expected=ref[bisect.bisect_right(times,t)-1][1]
  assert output.tobytes()==expected,(match,frame,t,'serialized image mismatch')
 assert struct.unpack_from('<HB',stream,cursor)==(last,255)
 fight=(P/f'PF{match:02}.DAT').read_bytes();assert image[32768:32768+len(fight)]==fight
 original=(P/f'native-intro/PI{match:02}.DAT').read_bytes()
 a,b=json.loads((P/f'native-intro/{match:02}-layout.json').read_text())['ranges']['audio']
 assert image[audio_at:audio_at+b-a]==original[a:b]
 result=dict(match=match,frames=frames,background_updates=updates,verified_pixel_bytes=frames*240*232,
             serialized_spi_replay_exact=True,music_bytes_exact=True,expanded_fight_bytes_exact=True,
             limitations=['Host replay only; combined AVR drawing and handoff remain unimplemented.'])
 (O/f'{match:02}-image-validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
if __name__=='__main__':
 for match in map(int,sys.argv[1:] or [11]):validate(match)
