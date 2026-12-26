"""Measure isolated AVR compositor; host supplies each frame's triplet palette."""
from pathlib import Path
import sys,json,struct,pickle,zlib,time
W=Path(__file__).resolve().parent;R=W.parent if W.name=='tools' else Path('C:/uzebox-master/demos/PunchOut')
sys.path.insert(0,str(R/'tools'))
import playable_probe as p
import native_intro_prototype as native
import capture_bout_intros as ci
O=R/'default/native-compositor-prototype' if W.name=='tools' else W/'native-raster-build'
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
 for match in map(int,sys.argv[1:] or [11,0]):
  image=(P/f'PI{match:02}.DAT').read_bytes();layout=json.loads((P/f'{match:02}-layout.json').read_text())['ranges']
  capture=pickle.loads(zlib.decompress((P/f'{match:02}.bin').read_bytes()))
  write('SPIRAM',0,image)
  write('SRAM',p.symbols['core']&4095,struct.pack('<HBBB',layout['framebuffer'][0],0,1,0)*232)
  put('po_scene_palette',1);write('SRAM',256,bytes(768))
  reads=p.var('po_sd_reads',2)
  for index,(timestamp,state) in enumerate(capture['frames'][:3]):
   put('po_scene',252 if index==0 else 251);decode_fields=done()
   assert read('SPIRAM',layout['state_buffer'][0],2345)==state,(match,index,'state')
   expected=ci.render(native.restore(state))
   colors=sorted({expected[i:i+3] for i in range(0,len(expected),3)})
   assert len(colors)<=256
   palette=bytes(colors[i][c] if i<len(colors) else 255 for c in range(3) for i in range(256))
   write('SRAM',256,palette)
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
   reports.append(report);print(report,flush=True)
  heap=p.symbols['__heap_start'];gap=read('SRAM',heap,0x1100-heap)
  untouched=next((i for i,b in enumerate(gap) if b!=0xA5),len(gap))
  print('stack gap',untouched,flush=True)
  assert untouched>=64,('stack margin',untouched)
 (O/'compositor-validation.json').write_text(json.dumps(dict(passed=True,checks=reports,stack_gap=untouched,
  limitations=['Host supplies each sorted triplet palette.','Benchmark omits title selection and normal scene animation to fit; not a playable distribution.','Fields include vsync alignment.']),indent=2)+'\n')
finally:p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 1');p.cmd('EMU_SET system_messages 1')
