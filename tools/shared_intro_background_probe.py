"""Measure remaining intro background/audio/priority storage; no AVR claims."""
from build_shared_intro_atlas import *
from build_bout_intros import changes
from resident_lz import _convert,unpack
from resident_deflate import pack as deflate
import bisect
def background(state):
 regs=state[-9:];oam=state[2048:2304];pixels=np.zeros((232,256),dtype=np.uint8);high=0
 for y in range(232):
  r=2 if y>oam[0] and not regs[5] else 0;scroll=regs[r]+256*regs[r+1];wy=y+regs[4]
  for col in range(33):
   wx=(scroll>>3)+col;nt=((wx>>5)&1)*1024;tile=state[nt+(wy>>3)*32+(wx&31)]
   attr=state[nt+960+(wy>>5)*8+((wx&31)>>2)];pal=(attr>>(((wy>>2)&4)|(wx&2)))&3
   bits=np.frombuffer(ci.pattern(regs[6]&31 if high else 0,tile,wy&7),dtype=np.uint8)
   values=np.where(bits,pal*4+bits,0);x=col*8-(scroll&7);lo=max(0,x);hi=min(256,x+8)
   if lo<hi:pixels[y,lo:hi]=values[lo-x:hi-x]
   if tile in (253,254):high=tile-253
 palette=np.array([ci.rgb_to_uzebox332(ci.NES_RGB[v&63]) for v in state[2304:2336]],dtype=np.uint8)
 for i in range(0,16,4):palette[i]=palette[i+16]
 return palette[pixels],pixels!=0
def composite_and_priority(state,bg,bgmask):
 out=bg.copy();oam=state[2048:2304];regs=state[-9:];height=regs[8]
 rgba=np.zeros((248,272),dtype=np.uint16);priority=np.zeros_like(rgba,dtype=np.uint8)
 palette=[ci.rgb_to_uzebox332(ci.NES_RGB[v&63]) for v in state[2320:2336]]
 for off in range(252,11,-4):
  sy,tile,attr,sx=oam[off:off+4];sy+=1
  if sy>=232:continue
  bank=(regs[6] if height==16 and tile&1 else regs[7])&31;first=tile&254 if height==16 else tile
  for dy in range(height):
   row=height-1-dy if attr&128 else dy;bits=ci.pattern(bank,first+row//8,row%8)
   if attr&64:bits=bits[::-1]
   for dx,v in enumerate(bits):
    if not v:continue
    y,x=sy+dy,sx+dx;color=palette[(attr&3)*4+v]
    rgba[y,x]=color+1;priority[y,x]=bool(attr&32)
    if y<232 and x<256 and not(attr&32 and bgmask[y,x]):out[y,x]=color
 (x,y),a=crop(rgba);pri=priority[y:y+a.shape[0],x:x+a.shape[1]].copy()
 # Verify whether a single winning sprite layer plus priority reproduces OAM.
 replay=bg.copy();area=rgba[:232,:256];pri_full=priority[:232,:256]
 visible=(area!=0)&~((pri_full!=0)&bgmask);replay[visible]=(area[visible]-1).astype(np.uint8)
 assert np.array_equal(replay,out),'overlapping OAM requires separate front/back layers'
 # Transparent-pixel priority is irrelevant; normalize whole uniform rows.
 for row,mask in zip(a,pri):
  values=set(map(int,mask[row!=0]))
  if len(values)==1:mask[:]=next(iter(values))
 packed=np.packbits(pri,axis=1).tobytes()
 return out,struct.pack('<BB',a.shape[1],a.shape[0])+packed
def analyze(match,cache_upper_rows=0):
 assert 0<=cache_upper_rows<=232
 d=pickle.loads(zlib.decompress((P/f'native-intro/{match:02}.bin').read_bytes()))
 ref=ci.capture(match)['frames'][:-1];times=[t for t,raw in ref]
 backgrounds=[];priority={};priority_timeline=[];checked=0
 for t,state in d['frames'][:-1]:
  bg,mask=background(state);full,pri=composite_and_priority(state,bg,mask)
  expected=ref[bisect.bisect_right(times,t)-1][1]
  assert full[:,8:248].tobytes()==expected,(match,t,'layer replay')
  checked+=len(expected);bg[:cache_upper_rows]=full[:cache_upper_rows];backgrounds.append((t,bg[:,8:248].tobytes()))
  if pri not in priority:priority[pri]=len(priority)
  priority_timeline.append(priority[pri])
 colors=sorted({raw[a:a+3] for t,raw in backgrounds for a in range(0,len(raw),3)})
 assert len(colors)<=256,(match,'background palette',len(colors))
 mapping={v:i for i,v in enumerate(colors)};bounds=[];fb=[]
 for y in range(232):
  lo=80;hi=0;uniform=set()
  for t,raw in backgrounds:
   row=raw[y*240:(y+1)*240];uniform.add(row[0]);xs=[x for x in range(80) if row[x*3:x*3+3]!=bytes([row[0]])*3]
   if xs:lo=min(lo,xs[0]);hi=max(hi,xs[-1]+1)
  assert len(uniform)==1
  if lo>=hi:lo,hi=0,1
  bounds.append((0,80) if y<cache_upper_rows else (lo,hi))
 for t,raw in backgrounds:
  fb.append(bytes(mapping[raw[y*240+x*3:y*240+x*3+3]] for y,(lo,hi) in enumerate(bounds) for x in range(lo,hi)))
 stream=bytearray();updates=0
 for i in range(1,len(fb)):
  if fb[i]==fb[i-1]:continue
  updates+=1;stream+=struct.pack('<H',backgrounds[i][0]);previous=0
  for at,payload in changes(fb[i-1],fb[i],3):
   stream+=struct.pack('<BH',len(payload),(at-previous)&65535)+payload;previous=at+len(payload)
  stream.append(0)
 stream+=struct.pack('<HB',d['frames'][-1][0],255)
 variants=[]
 for bits in range(9,14):
  packed=_convert(deflate(bytes(stream),bits));assert unpack(packed,len(stream))==stream
  variants.append((len(packed)+(1<<bits),len(packed),1<<bits,packed))
 total,compressed,history,packed=min(variants,key=lambda r:r[0])
 replay=bytearray(fb[0]);at=0
 for i in range(len(fb)):
  if i and fb[i]!=fb[i-1]:
   assert struct.unpack_from('<H',stream,at)[0]==backgrounds[i][0];at+=2;previous=0
   while stream[at]:
    n,delta=struct.unpack_from('<BH',stream,at);at+=3;dst=(previous+delta)&65535
    replay[dst:dst+n]=stream[at:at+n];at+=n;previous=dst+n
   at+=1
  assert replay==fb[i]
  restored=bytearray();position=0
  for y,(lo,hi) in enumerate(bounds):
   color=backgrounds[i][1][y*240]
   restored+=bytes([color])*(lo*3)
   restored+=b''.join(colors[v] for v in replay[position:position+hi-lo]);position+=hi-lo
   restored+=bytes([color])*((80-hi)*3)
  assert restored==backgrounds[i][1]
 # Reuse the current descriptor codec for each priority bitmap.
 priority_blocks=[pack(pri) for pri in priority]
 for expected,block in zip(priority,priority_blocks):
  restored=bytearray();i=0
  while i<len(block):
   token=block[i];i+=1
   if token&128:
    distance=block[i];i+=1
    for _ in range((token&127)+3):restored.append(restored[-distance])
   else:restored+=block[i:i+token];i+=token
  assert restored==expected
 priority_cost=sum(len(p) for p in priority_blocks)+4*len(priority_blocks)+len(priority_timeline)
 native=json.loads((P/f'native-intro/{match:02}-prototype.json').read_text())
 atlas=json.loads((O/f'{match:02}-shared.json').read_text())
 costs=dict(opponent_resource=atlas['resource_bytes'],background_framebuffer=len(fb[0]),
            background_stream=compressed,history=history,background_palette=768,
            background_row_records=1160,priority=priority_cost,audio=native['costs']['audio'],
            new_header=64,history_alignment_allowance=255)
 spi=(P/f'PF{match:02}.DAT').stat().st_size+sum(costs.values())
 report=dict(match=match,verified_scene_pixel_bytes=checked,all_scene_layers_exact=True,
             frames=len(fb),background_updates=updates,background_colors=len(colors),priority_masks=len(priority),
             costs=costs,total_spi_estimate=spi,spi_estimate_free=131072-spi,
             caveats=['Aggregate storage estimate, not an allocated runtime image.',
                      'Background playback, priority masking, upper-screen drawing and common-data handoff are not implemented on AVR.'])
 (O/f'{match:02}-background.json').write_text(json.dumps(report,indent=2)+'\n')
 (O/f'BG{match:02}.LZ').write_bytes(packed)
 # Concrete resident layout: shared opponent resource stays at zero, and the
 # complete expanded fight file stays at 32768. Reuse spare PIA0 header bytes.
 ia=(O/f'IA{match:02}.DAT').read_bytes();fight=(P/f'PF{match:02}.DAT').read_bytes()
 image=bytearray(131072);image[:len(ia)]=ia;image[32768:32768+len(fight)]=fight
 ranges={'opponent_resource':[0,len(ia)],'fight':[32768,32768+len(fight)]};cursor=len(ia)
 def place(name,data,alignment=1):
  nonlocal cursor
  cursor=(cursor+alignment-1)//alignment*alignment;start=cursor;cursor+=len(data)
  assert cursor<=32768,(match,name,'low bank overflow',cursor)
  ranges[name]=[start,cursor];image[start:cursor]=data;return start
 hist_at=place('history',bytes(history),256)
 fb_at=place('background_framebuffer',fb[0]);stream_at=place('background_stream',packed)
 palette=bytes(colors[i][c] if i<len(colors) else 0 for c in range(3) for i in range(256))
 palette_at=place('background_palette',palette)
 rows=bytearray();offset=0
 for y,(lo,hi) in enumerate(bounds):
  rows+=struct.pack('<HBBB',fb_at+offset,lo,hi-lo,backgrounds[0][1][y*240]);offset+=hi-lo
 rows_at=place('background_rows',rows)
 priority_data=bytearray(4*len(priority_blocks))
 for i,block in enumerate(priority_blocks):
  struct.pack_into('<HH',priority_data,i*4,len(priority_data),len(block));priority_data+=block
 priority_at=place('priority',priority_data)
 priority_time_at=place('priority_timeline',bytes(priority_timeline))
 old=(P/f'native-intro/PI{match:02}.DAT').read_bytes()
 old_layout=json.loads((P/f'native-intro/{match:02}-layout.json').read_text())['ranges']
 a,b=old_layout['audio'];audio_at=place('audio',old[a:b])
 image[:4]=b'PIA1'
 struct.pack_into('<8I',image,16,fb_at,stream_at,hist_at,palette_at,rows_at,priority_at,audio_at,priority_time_at)
 struct.pack_into('<IHBBHHHH',image,48,len(stream),history,len(priority_blocks),0,len(packed),len(fb[0]),backgrounds[0][0],d['frames'][-1][0])
 assert image[32768:32768+len(fight)]==fight
 spans=sorted(ranges.values());assert all(b<=c for (a,b),(c,e) in zip(spans,spans[1:]))
 (O/f'SI{match:02}.DAT').write_bytes(image)
 report['concrete_layout']=ranges
 report['concrete_spi_free']=32768-cursor+131072-32768-len(fight)
 report['background_patch_replay_exact']=True
 report['caveats'][0]='Concrete SPI image assembled; runtime rendering/scratch requirements are not yet proven for the combined player.'
 (O/f'{match:02}-background.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report),flush=True)
if __name__=='__main__':
 for match in map(int,sys.argv[1:] or [11]):analyze(match)
