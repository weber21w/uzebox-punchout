"""Measure direct resident-atlas upper composition; no scheduling claims."""
from pathlib import Path
import sys,json,struct,pickle,zlib,bisect
from itertools import product
import numpy as np
W=Path(__file__).resolve().parent
R=W.parent if W.name=='tools' else Path('C:/uzebox-master/demos/PunchOut')
sys.path.insert(0,str(R/'tools'))
import playable_probe as p
import shared_intro_background_probe as bg
from build_shared_intro_atlas import decode_descriptor
from upper_atlas_lookup import build as build_lookup
O=R/'default/upper-atlas-prototype' if W.name=='tools' else W/'upper-atlas-build'
P=R/'default/playable';A=R/'default/shared-intro-assets'
p.symbols.clear()
for line in (O/'symbols.txt').read_text().splitlines():
 parts=line.split()
 if len(parts) in (3,4):p.symbols[parts[-1]]=int(parts[0],16)&65535
def write(region,address,data):
 for i in range(0,len(data),64):p.cmd(f'WRITE_MEM {region} {address+i} '+' '.join(map(str,data[i:i+64])))
def read(region,address,n):
 if region=='SRAM':return b''.join(p.read(address+i,min(128,n-i)) for i in range(0,n,128))
 return b''.join(bytes(p.cmd(f'READ_MEM {region} {address+i} {min(128,n-i)}')['values']) for i in range(0,n,128))
def put(name,v):write('SRAM',p.symbols[name]&4095,bytes([v]))
try:
 p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 0');p.cmd('EMU_SET system_messages 0')
 p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.run(1200)
 match=11;asset=(A/f'IA{match:02}.DAT').read_bytes();fight=(P/f'PF{match:02}.DAT').read_bytes()
 native=pickle.loads(zlib.decompress((P/f'native-intro/{match:02}.bin').read_bytes()))['frames'][:-1]
 reference=bg.ci.capture(match)['frames'][:-1];times=[t for t,raw in reference]
 first_background=bg.background(native[0][1])[0][:80,8:248].tobytes()
 colors=sorted({raw[i:i+3] for raw in [first_background]+[raw[:80*240] for t,raw in reference] for i in range(0,len(raw),3)})
 test_floor=first_background[79*240]
 test_colors=sorted(set(b''.join(colors))-{test_floor})
 test_background,test_sprite=test_colors[0],test_colors[-1]
 colors=sorted(set(colors)|{bytes(v) for v in product((test_floor,test_background,test_sprite),repeat=3)})
 assert len(colors)<256;lookup={v:i for i,v in enumerate(colors)}
 rgb_values=sorted(set(b''.join(colors)));assert len(rgb_values)<=16
 rgb_map,hash_data=build_lookup(colors)
 palette=bytes(colors[i][c] if i<len(colors) else 0 for c in range(3) for i in range(256))
 directory,timeline=struct.unpack_from('<HH',asset,8)
 frames=list(struct.iter_unpack('<HBhh',asset[timeline:]));assert len(frames)==len(native)
 floor=first_background[79*240];blank=lookup[bytes([floor])*3]
 commands=b''.join(struct.pack('<HBBB',10240+y*80,0,80,floor) if y<80 else struct.pack('<HBBB',16640,0,1,floor) for y in range(232))
 put('po_page',250);put('po_loading',0);put('po_enabled',0);put('po_scene',250)
 write('SPIRAM',32768,fight);write('SPIRAM',0,asset);write('SPIRAM',16640,bytes([blank]))
 write('SRAM',p.symbols['core']&4095,commands);write('SRAM',256,palette)
 compact=bytearray(512)
 for index,(a,b,c) in enumerate(colors):
  struct.pack_into('<H',compact,index*2,rgb_map[a]|(rgb_map[b]<<4)|(rgb_map[c]<<8))
 write('SRAM',(p.symbols['po_storage']+64)&4095,compact)
 write('SRAM',(p.symbols['po_lines']+128)&4095,hash_data)
 put('po_scene_palette',1);put('po_pose',len(colors));put('po_blue',rgb_map[floor])
 selected={0,len(frames)//4,len(frames)//2,3*len(frames)//4,len(frames)-1}
 active=[i for i,(_,_,_,y) in enumerate(frames) if y<80]
 selected.add(active[-1]);selected.add(active[len(active)//2])
 profiling='--profile' in sys.argv
 if profiling:selected={35}
 reports=[];sd=p.var('po_sd_reads',2)
 for i in sorted(selected):
  t,pose,x,y=frames[i];nt,state=native[i];assert t==nt
  background,mask=bg.background(state);full,priority=bg.composite_and_priority(state,background,mask)
  assert full[:,8:248].tobytes()==reference[bisect.bisect_right(times,t)-1][1]
  width,height,offset,n,enemy_palette=struct.unpack_from('<BBHH16s',asset,directory+pose*22)
  descriptors=decode_descriptor(asset[offset:offset+n],height)
  pw,ph=priority[:2];pri=np.unpackbits(np.frombuffer(priority[2:],dtype=np.uint8).reshape(ph,(pw+7)//8),axis=1)[:,:pw]
  records=bytearray(80*13);used=0;atlas_bytes=0;priority_modes=[0,0,0]
  for row,(lo,hi,flags) in enumerate(descriptors):
   yy=y+row
   if not 0<=yy<80:continue
   source=lo+hi*256+((flags>>7)<<16);xoff=(flags&127)-(128 if flags&64 else 0)
   raw=fight[source-32768:source-32768+32] if source>=32768 else asset[source:source+32]
   pixels=[v for byte in raw for v in (byte>>4,byte&15)]
   visible=[dx for dx,v in enumerate(pixels) if v and 0<=x+xoff+dx<240]
   if not visible:continue
   first_byte=min(visible)//2;last_byte=max(visible)//2+1
   source+=first_byte;byte_count=last_byte-first_byte;atlas_bytes+=byte_count
   bits=np.zeros(64,dtype=np.uint8)
   for dx in range(64):
    original=dx+first_byte*2
    if original<64 and 0<=xoff+original<pw:bits[dx]=pri[row,xoff+original]
   active_priorities={int(bits[dx-first_byte*2]) for dx in visible}
   mode=next(iter(active_priorities)) if len(active_priorities)==1 else 2
   priority_modes[mode]+=1
   address=struct.pack('<HBh',source&65535,(source>>16)|((byte_count-1)<<1)|(mode<<6),x+xoff+first_byte*2)
   records[yy*13:yy*13+13]=address+np.packbits(bits).tobytes();used+=1
  rawbg=background[:80,8:248].tobytes()
  fb=bytes(lookup[rawbg[j:j+3]] for j in range(0,len(rawbg),3))
  write('SPIRAM',10240,fb);write('SPIRAM',8192,records)
  write('SRAM',(p.symbols['po_storage']+600)&4095,bytes(rgb_map[v] for v in enemy_palette))
  write('SRAM',1024,bytes((rgb_map[enemy_palette[v>>4]]<<4)|rgb_map[enemy_palette[v&15]] for v in range(256)))
  put('po_enabled',1)
  p.cmd('SCANLINE_PROFILE ENABLE');p.cmd('SCANLINE_PROFILE CLEAR')
  if profiling:p.cmd('PROFILE CLEAR');p.cmd('PROFILE ON')
  put('po_loading',1)
  for fields in range(200):
   if not p.var('po_loading'):break
   p.run(1)
  else:raise AssertionError('upper preparation timeout')
  if profiling:
   p.cmd('PROFILE OFF');profile=[]
   for address in range(0,32768,128):profile+=p.cmd(f'READ_PROFILE {address} 128')['samples']
   (O/'upper-profile.json').write_text(json.dumps(profile))
  actual=read('SPIRAM',10240,6400)
  rgb=b''.join(colors[index] for index in actual)
  assert rgb==full[:80,8:248].tobytes(),(i,t,'upper pixels')
  assert p.var('po_sd_reads',2)==sd
  rows=[]
  for start in range(15,247,16):rows+=p.cmd(f'SCANLINE_PROFILE ROWS {start} {min(16,247-start)}')['rows']
  assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
  report=dict(frame=i,nes_field=t,atlas_rows=used,atlas_bytes=atlas_bytes,priority_modes=priority_modes,prepare_fields=fields,exact=True)
  reports.append(report);print(report,flush=True)
  if i==0:p.cmd(f'SCREENSHOT {O/"upper-atlas.png"}')
 # Exercise clipping, transparency, and both priority branches independently
 # of which combinations happen to occur in the seven natural samples.
 synthetic=0;row_y=20
 write('SPIRAM',10240,bytes([blank])*6400)
 raw=bytes([0x10,0x01,0x11,0x00])*8
 write('SPIRAM',7000,raw)
 synthetic_palette=bytes([rgb_map[floor],rgb_map[test_sprite]]+[0]*14)
 write('SRAM',(p.symbols['po_storage']+600)&4095,synthetic_palette)
 write('SRAM',1024,bytes((synthetic_palette[v>>4]<<4)|synthetic_palette[v&15] for v in range(256)))
 for x in (-64,-2,-1,0,1,177,209,238,239,240):
  for mode in range(3):
   background=bytes(floor if pixel%4<2 else test_background for pixel in range(240))
   expected=bytearray(background);priority=bytes([0xA5])*8
   for dx,index in enumerate(v for b in raw for v in (b>>4,b&15)):
    at=x+dx;behind=mode==1 or (mode==2 and priority[dx>>3]&(128>>(dx&7)))
    if index and 0<=at<240 and (not behind or expected[at]==floor):expected[at]=test_sprite
   encoded=bytes(lookup[background[a:a+3]] for a in range(0,240,3))
   write('SPIRAM',10240+row_y*80,encoded)
   records=bytearray(80*13)
   records[row_y*13:row_y*13+13]=struct.pack('<HBh',7000,62|(mode<<6),x)+priority
   write('SPIRAM',8192,records)
   if x==209:p.cmd('SCANLINE_PROFILE CLEAR')
   put('po_loading',1)
   for fields in range(30):
    if not p.var('po_loading'):break
    p.run(1)
   else:raise AssertionError('synthetic preparation timeout')
   region=read('SPIRAM',10240+(row_y-1)*80,240)
   assert region[:80]==bytes([blank])*80 and region[160:]==bytes([blank])*80
   assert b''.join(colors[v] for v in region[80:160])==expected,(x,mode,'synthetic clipping/priority')
   if x==209:
    rows=[]
    for start in range(15,247,16):rows+=p.cmd(f'SCANLINE_PROFILE ROWS {start} {min(16,247-start)}')['rows']
    assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
   synthetic+=1
 print(dict(synthetic_cases=synthetic,exact=True),flush=True)
 assert p.var('po_sd_reads',2)==sd
 heap=p.symbols['__heap_start'];gap=read('SRAM',heap,0x1100-heap)
 untouched=next((i for i,b in enumerate(gap) if b!=0xA5),len(gap));assert untouched>=64
 result=dict(passed=True,frames=reports,sd_reads=0,scanline_cycles=1820,minimum_stack_gap=untouched,
  synthetic_cases=synthetic,synthetic_clipping_transparency_priority_exact=True,
  lookup_bytes=1088,distinct_rgb_colors=len(rgb_values),triplet_colors=len(colors),
  limitations=['Host supplies clean background, resolved atlas rows, palette, and priority masks.',
   'No pose decoding, dirty-region restoration, background animation, music, or timeline scheduling.',
   'Existing cropped raster uses six-cycle pixels; this is not the final fight-compatible upper scanout.',
   'Only Sandman tested; priority opacity uses the floor-color rule validated for this capture.'])
 (O/('upper-profile-validation.json' if profiling else 'upper-validation.json')).write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps(result),flush=True)
finally:
 p.cmd('PAUSE');p.cmd(f'LOAD_ROM WAIT {R/"default/PUNCHOUT.UZE"}');p.cmd('PAUSE')
 p.cmd('EMU_SET frame_limiter 1');p.cmd('EMU_SET system_messages 1')
