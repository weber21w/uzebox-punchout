"""Verify the finite New Game opening, decoded pixels/audio and live routing."""
from pathlib import Path
import struct,json,sys
from build_opening_scene import capture
from extract_playable_audio import encode
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
raw=(O/'SC99.DAT').read_bytes();frames,audio=capture()
assert raw[:4]==b'PSC2' and raw[10]==4 and raw[260:264]==b'RAW1'
pixels=bytearray(raw[1280:19840]);palette=bytearray(raw[512:1280]);at=struct.unpack_from('<H',raw,256)[0];events=[]
def word():
 global at
 v=struct.unpack_from('<H',raw,at)[0];at+=2;return v
while True:
 time=word()
 while True:
  dst=word()
  if dst==65534:
   assert time==len(audio);break
  if dst==65535:break
  n=raw[at];at+=1;source=word();assert 0<n<=128
  target=palette if dst&32768 else pixels;dest=dst&32767 if dst&32768 else dst-1280
  assert 0<=dest and dest+n<=len(target);target[dest:dest+n]=raw[source:source+n]
 if dst==65534:break
 decoded=bytes(palette[c*256+v] for v in pixels for c in range(3))
 expected=next(p for t,p in reversed(frames) if t<=time)
 assert decoded==expected,('frame',time)
 events.append(time)
a=struct.unpack_from('<H',raw,8)[0];expected=struct.pack('<5H',10,0,0,0,0)+encode(audio,None)+bytes(17);assert raw[a:a+len(expected)]==expected
assert len(events)==len(frames)-1
assert (O/'SC0.DAT').read_bytes()[10]==113
cart=(O/'PUNCHOUT.UZE').read_bytes();sector,count=struct.unpack_from('<HH',cart,121*512+8+113*4);assert cart[sector*512:(sector+count)*512]==raw
report=dict(frames=len(frames),duration_fields=len(audio),pixels=True,audio=True,packaged=True,routes=[])
if '--emulator' in sys.argv:
 from playable_probe import *
 def put(n,v):cmd(f'WRITE_MEM SRAM {symbols[n]&4095} {v}')
 def region(kind,a,n):return b''.join(bytes(cmd(f'READ_MEM {kind} {k} {min(128,a+n-k)}')['values']) for k in range(a,a+n,128))
 def loaded():
  for _ in range(100):
   if var('po_enabled') and not var('po_loading'):return
   run(10)
  raise AssertionError(state())
 for match,next_scene in ((0,39),(2,110)):
  cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200)
  assert var('po_scene')==14;put('po_opponent',match)
  cmd('SET_INPUT 0 8 4');run(4);cmd('SET_INPUT 0 0 1');run(3);loaded()
  assert var('po_scene')==113,state();checks=0
  for _ in range(60):
   if var('po_scene')!=113:break
   age=var('po_age',2);due=var('po_anim_due',2)
   if due>age:
    pal=region('SRAM',var('po_scene_palette')*256&4095,768);ids=region('SPIRAM',1280,18560)
    observed=bytes(pal[c*256+v] for v in ids for c in range(3))
    expected=next(p for t,p in reversed(frames) if t<due)
    assert observed==expected,(match,age,due,'pixels');checks+=1
   run(10)
  loaded();assert var('po_scene')==next_scene,(match,var('po_scene'));assert checks>=5,checks
  report['routes'].append(dict(match=match,next=next_scene,pixel_checkpoints=checks))
 cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
(O/'opening-validation.json').write_text(json.dumps(report,indent=2));print('PASS OPENING',report)
