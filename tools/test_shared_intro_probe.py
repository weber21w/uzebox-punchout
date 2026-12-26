"""Exercise PIA0 descriptors with the unchanged fight renderer on AVR.

Poses are placed at a fixed supported floor position. This is not an intro
player and does not claim to solve upper-screen background composition.
"""
from pathlib import Path
import sys,json,struct,pickle,zlib
import numpy as np
W=Path(__file__).resolve().parent;R=W.parent if W.name=='tools' else Path('C:/uzebox-master/demos/PunchOut')
sys.path.insert(0,str(R/'tools'))
import playable_probe as p
from build_shared_intro_atlas import decode_descriptor,enemy,key
O=R/'default/shared-intro-prototype' if W.name=='tools' else W/'shared-intro-build'
A=R/'default/shared-intro-assets' if W.name=='tools' else W/'intro-atlas-prototype';P=R/'default/playable'
p.symbols.clear()
for line in (O/'symbols.txt').read_text().splitlines():
 parts=line.split()
 if len(parts) in (3,4):p.symbols[parts[-1]]=int(parts[0],16)&65535
def write(region,a,data):
 for i in range(0,len(data),64):p.cmd(f'WRITE_MEM {region} {a+i} '+' '.join(map(str,data[i:i+64])))
def read(a,n):return b''.join(p.read(a+i,min(128,n-i)) for i in range(0,n,128))
def put(n,v):write('SRAM',p.symbols[n]&4095,bytes([v]))
def done():
 for fields in range(120):
  if not p.var('po_loading'):return fields
  p.run(1)
 raise AssertionError('pose preparation timeout')
try:
 p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 0');p.cmd('EMU_SET system_messages 0')
 p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.run(1200)
 reports=[]
 for match in map(int,sys.argv[1:] or [11,13,0]):
  fight=(P/f'PF{match:02}.DAT').read_bytes();asset=(A/f'IA{match:02}.DAT').read_bytes()
  captured=pickle.loads(zlib.decompress((P/f'native-intro/{match:02}.bin').read_bytes()))
  shapes={}
  for t,state in captured['frames'][:-1]:
   xy,a=enemy(state);shapes.setdefault(key(a),a)
  put('po_page',250);put('po_enabled',0);put('po_loading',0)
  write('SPIRAM',32768,fight);write('SPIRAM',0,asset)
  count=struct.unpack_from('<H',asset,4)[0];directory=struct.unpack_from('<H',asset,8)[0]
  expected_shapes=list(shapes.values());assert len(expected_shapes)==count
  sd=p.var('po_sd_reads',2);fields=[];blank=(O/'Playable.bin').read_bytes()[p.symbols['po_mac_rows']:p.symbols['po_mac_rows']+2]
  dummy=struct.unpack_from('<I',fight,24)[0]
  for pose in range(count):
   put('po_pose',pose);put('po_loading',1);elapsed=done();fields.append(elapsed)
   width,height,offset,n,palette=struct.unpack_from('<BBHH16s',asset,directory+pose*22)
   expected=decode_descriptor(asset[offset:offset+n],height)
   commands=read(p.symbols['po_commands'],152*6)
   actual_palette=read(256,256);assert actual_palette==bytes(palette[i>>4] for i in range(256))
   reconstructed=np.zeros((height,width),dtype=np.uint16)
   for y in range(152):
    cmd=commands[y*6:y*6+6]
    assert cmd[3:5]==blank and cmd[5]==88
    if y<height:
     lo,hi,flags=expected[y];x=(flags&127)-(128 if flags&64 else 0)
     assert cmd[:3]==bytes([lo,hi,(flags&128)|(x+64)]),(match,pose,y,cmd[:3],lo,hi,flags)
     addr=cmd[0]+256*cmd[1]+((cmd[2]>>7)<<16)
     raw=fight[addr-32768:addr-32768+32] if addr>=32768 else asset[addr:addr+32]
     for dx,v in enumerate(v for byte in raw for v in (byte>>4,byte&15)):
      if v:reconstructed[y,x+dx]=actual_palette[v<<4]+1
    else:assert cmd[:3]==bytes([dummy&255,(dummy>>8)&255,64|((dummy>>16)<<7)])
   assert np.array_equal(reconstructed,expected_shapes[pose]),(match,pose,'decoded pixels')
   assert p.var('po_sd_reads',2)==sd
   p.cmd('SCANLINE_PROFILE ENABLE');p.run(4)
   rows=[]
   for y in range(15,247,16):rows+=p.cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
   assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
   print(dict(match=match,pose=pose,prepare_fields=elapsed,exact=True),flush=True)
  shot=O/f'shared-{match}.png';p.cmd(f'SCREENSHOT {shot}')
  reports.append(dict(match=match,poses=count,prepare_fields=fields,all_commands_and_palette_exact=True,
                      all_reconstructed_opponent_pixels_exact=True,sd_reads=0,scanline_cycles=1820))
 heap=p.symbols['__heap_start'];gap=read(heap,0x1100-heap)
 untouched=next((i for i,b in enumerate(gap) if b!=0xA5),len(gap));assert untouched>=64
 result=dict(passed=True,checks=reports,minimum_stack_gap=untouched,
  limitations=['Host supplies resident assets and selects poses. No timeline or audio scheduling.',
               'Fixed floor placement only. Upper-screen composition and original priority masking are unimplemented.',
               'Field counts include main-loop/vsync alignment; scanout is the unchanged fight ISR.',
               'Prepared row commands and palettes are verified; screenshot pixels are not used as the equality oracle.'])
 (O/'shared-validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
finally:
 p.cmd('PAUSE');p.cmd(f'LOAD_ROM WAIT {R/"default/PUNCHOUT.UZE"}');p.cmd('PAUSE')
 p.cmd('EMU_SET frame_limiter 1');p.cmd('EMU_SET system_messages 1')
