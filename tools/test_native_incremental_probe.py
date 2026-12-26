"""Measure isolated AVR compositor; host supplies each frame's triplet palette."""
from pathlib import Path
import sys,json,struct,pickle,zlib,time
W=Path(__file__).resolve().parent;R=W.parent if W.name=='tools' else Path('C:/uzebox-master/demos/PunchOut')
sys.path.insert(0,str(R/'tools'))
import playable_probe as p
import native_intro_prototype as native
import capture_bout_intros as ci
from incremental_intro_fixture import fixture,damage
O=R/'default/native-incremental-prototype' if W.name=='tools' else W/'native-incremental-build'
P=R/'default/playable/native-intro'
p.symbols.clear()
for line in (O/'symbols.txt').read_text().splitlines():
 parts=line.split()
 if len(parts) in (3,4):p.symbols[parts[-1]]=int(parts[0],16)&65535
def write(region,a,data):
 for i in range(0,len(data),64):p.cmd(f'WRITE_MEM {region} {a+i} '+' '.join(map(str,data[i:i+64])))
def read(region,a,n):
 if region=='SRAM':return b''.join(p.read(a+i,min(128,n-i)) for i in range(0,n,128))
 return b''.join(bytes(p.cmd(f'READ_MEM {region} {a+i} {min(128,n-i)}')['values']) for i in range(0,n,128))
def put(n,v):write('SRAM',p.symbols[n]&4095,bytes([v]))
def done(limit=2000):
 for n in range(limit):
  if p.var('po_scene')==250:return n
  p.run(1)
 raise AssertionError('native operation did not complete')
try:
 p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 0');p.cmd('EMU_SET system_messages 0')
 p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.run(1200)
 reports=[]
 for match in map(int,sys.argv[1:] or [11]):
  f=fixture(match);image=f['image'];layout=f['ranges'];capture=f['capture'];palette=f['palette']
  write('SPIRAM',0,image)
  write('SRAM',p.symbols['core']&4095,f['commands'])
  put('po_scene_palette',1);write('SRAM',256,palette)
  reads=p.var('po_sd_reads',2)
  selected={1,2,3,len(f['frames'])//2,len(f['frames'])-1}
  previous_rendered=0
  for index,(timestamp,state) in enumerate(capture['frames'][:-1]):
   put('po_scene',252 if index==0 else 251);decode_fields=done()
   assert read('SPIRAM',layout['state_buffer'][0],2345)==state,(match,index,'state')
   if index not in selected:continue
   expected=f['frames'][index];previous=f['frames'][index-1]
   if previous_rendered!=index-1:
    colors=sorted({raw[i:i+3] for raw in f['frames'] for i in range(0,len(raw),3)})
    mapping={v:i for i,v in enumerate(colors)};pixels=bytearray()
    for y,(lo,hi,color) in enumerate(f['bounds']):
     pixels.extend(mapping[previous[y*240+x*3:y*240+x*3+3]] for x in range(lo,hi))
    write('SPIRAM',layout['framebuffer'][0],pixels)
   metadata,dirty_rows,dirty_triplets=damage(previous,expected,state)
   write('SPIRAM',layout['row_commands'][0],metadata)
   p.cmd('SCANLINE_PROFILE ENABLE');put('po_scene',253);fields=done()
   print('rendered',match,index,'fields',fields,flush=True)
   commands=read('SRAM',p.symbols['core']&4095,1160)
   fb=read('SPIRAM',*([layout['framebuffer'][0],layout['framebuffer'][1]-layout['framebuffer'][0]]))
   actual=bytearray()
   for addr,left,count,color in struct.iter_unpack('<HBBB',commands):
    assert 1<=count<=80 and left+count<=80,(addr,left,count,color)
    actual.extend(bytes([color])*(left*3))
    for v in fb[addr-layout['framebuffer'][0]:addr-layout['framebuffer'][0]+count]:actual.extend(palette[v+c*256] for c in range(3))
    actual.extend(bytes([color])*((80-left-count)*3))
   mismatch=[i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b]
   (O/f'compose-{match}-{index}-actual.bin').write_bytes(actual)
   (O/f'compose-{match}-{index}-expected.bin').write_bytes(expected)
   assert len(actual)==len(expected) and not mismatch,(match,index,len(actual),len(mismatch),mismatch[:20])
   assert read('SPIRAM',layout['state_buffer'][0],2345)==state
   assert p.var('po_sd_reads',2)==reads
   rows=[]
   for y in range(15,247,16):rows+=p.cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
   assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
   report=dict(match=match,index=index,timestamp=timestamp,decode_fields=decode_fields,compose_fields=fields,pixels_exact=True,sd_reads=0,scanline_cycles=1820)
   report.update(dirty_rows=dirty_rows,dirty_triplets=dirty_triplets,
                 available_fields=timestamp-capture['frames'][index-1][0])
   reports.append(report);previous_rendered=index;print(report,flush=True)
  heap=p.symbols['__heap_start'];gap=read('SRAM',heap,0x1100-heap)
  untouched=next((i for i,b in enumerate(gap) if b!=0xA5),len(gap))
  print('stack gap',untouched,flush=True)
  assert untouched>=64,('stack margin',untouched)
 (O/'incremental-validation.json').write_text(json.dumps(dict(passed=True,checks=reports,stack_gap=untouched,
  limitations=['Host supplies initial framebuffer, a fixed global palette, per-row damage bounds and MMC2 latch state; automatic damage tracking is not implemented.','Benchmark omits title selection and normal scene animation to fit; not a playable distribution.','Fields include vsync alignment.']),indent=2)+'\n')
finally:
 p.cmd('PAUSE');p.cmd(f'LOAD_ROM WAIT {R/"default/PUNCHOUT.UZE"}')
 p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 1');p.cmd('EMU_SET system_messages 1')
