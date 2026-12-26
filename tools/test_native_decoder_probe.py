from pathlib import Path
import sys,json,struct,pickle,zlib
W=Path(__file__).resolve().parent;R=W.parent if W.name=='tools' else Path('C:/uzebox-master/demos/PunchOut')
sys.path.insert(0,str(R/'tools'));import playable_probe as p
O=R/'default/native-raster-prototype' if W.name=='tools' else W/'native-raster-build'
P=R/'default/playable/native-intro'
p.symbols.clear()
for line in (O/'symbols.txt').read_text().splitlines():
 parts=line.split()
 if len(parts) in (3,4):p.symbols[parts[-1]]=int(parts[0],16)&65535
def write(region,a,data):
 for i in range(0,len(data),64):p.cmd(f'WRITE_MEM {region} {a+i} '+' '.join(map(str,data[i:i+64])))
def put(n,v):write('SRAM',p.symbols[n]&4095,bytes([v]))
def done():
 for n in range(90):
  if p.var('po_scene')==250:return n
  p.run(1)
 raise AssertionError('decoder did not complete')
try:
 p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 0');p.cmd('EMU_SET system_messages 0')
 p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.run(1200)
 reports=[]
 for match in map(int,sys.argv[1:] or [11,0]):
  image=(P/f'PI{match:02}.DAT').read_bytes();layout=json.loads((P/f'{match:02}-layout.json').read_text())['ranges']
  capture=pickle.loads(zlib.decompress((P/f'{match:02}.bin').read_bytes()))
  # All data is pre-resident; no SD or host writes occur during a state update.
  write('SPIRAM',0,image)
  write('SRAM',p.symbols['core']&4095,struct.pack('<HBBB',layout['framebuffer'][0],0,1,0)*232)
  put('po_scene_palette',1);write('SRAM',256,bytes(768))
  reads=p.var('po_sd_reads',2);fields=[]
  state_at=layout['state_buffer'][0]
  p.cmd('SCANLINE_PROFILE ENABLE')
  for index,(time,raw) in enumerate(capture['frames'][:-1]):
   put('po_scene',252 if index==0 else 251);elapsed=done();fields.append(elapsed)
   actual=b''.join(bytes(p.cmd(f'READ_MEM SPIRAM {state_at+i} {min(128,2345-i)}')['values']) for i in range(0,2345,128))
   assert actual==raw,(match,index,time,next((i for i,(a,b) in enumerate(zip(actual,raw)) if a!=b),None))
   assert p.var('po_sd_reads',2)==reads
  rows=[]
  for y in range(15,247,16):rows+=p.cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
  assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
  report=dict(match=match,states=len(fields),state_bytes_checked=len(fields)*2345,
    initial_state_fields=fields[0],max_update_fields=max(fields[1:]),mean_update_fields=sum(fields[1:])/len(fields[1:]),
    all_state_bytes_exact=True,sd_reads_during_updates=0,scanline_cycles=1820)
  reports.append(report);print(report,flush=True)
 heap=p.symbols['__heap_start'];gap=b''.join(p.read(a,min(128,0x1100-a)) for a in range(heap,0x1100,128))
 untouched=next((i for i,b in enumerate(gap) if b!=0xA5),len(gap))
 assert untouched>=64,('stack margin',untouched)
 print('minimum stack gap',untouched,flush=True)
 (O/'decoder-validation.json').write_text(json.dumps(dict(passed=True,matches=reports,minimum_stack_gap=untouched,
    timing_scope='Whole-field polling bounds include main-loop/vsync alignment; these are not decoder-only CPU cycle measurements.'),indent=2)+'\n')
finally:p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 1');p.cmd('EMU_SET system_messages 1')
