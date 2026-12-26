"""Check every packed profile loop, plus actual playback when --emulator is set."""
import json,struct,sys
from pathlib import Path
O=Path(__file__).resolve().parents[1]/'default/playable'
def frames(raw):
 start=struct.unpack_from('<H',raw,256)[0];assert start
 at=start;history=bytearray();block=bytearray();pos=0
 def word():return byte()|(byte()<<8)
 cursor=0
 def byte():
  nonlocal at,pos,block,cursor
  if raw[260:264]==b'RAW1':
   value=raw[at];at+=1;return value
  if pos==len(block):
   target=cursor+320
   while len(history)<target:
    token=raw[at];at+=1
    if token&128:
     distance=raw[at];at+=1
     for _ in range((token&127)+3):history.append(history[-distance])
    else:history.extend(raw[at:at+token]);at+=token
   staged=history[cursor:target];cursor=target;block=bytearray(320);pos=0
   for c in range(5):
    value=0
    for j in range(64):
     value=(value+staged[c*64+j])&255;block[c+5*j]=value
  value=block[pos];pos+=1;return value
 initial=raw[1280:19840];pixels=bytearray(initial);result=[(0,initial)]
 y=raw[13];previous=0
 for _ in range(200):
  time=word();assert previous<=time<=484;previous=time
  while True:
   dst=word()
   if dst==65533:
    assert pixels==initial,'loop does not restore initial pixels'
    assert len({p for t,p in result})>1,'static profile'
    return result,time
   if dst==65535:result.append((time,bytes(pixels)));break
   n=byte();source=word();assert 0<n<=128 and 1280<=dst<19840 and dst+n<=19840
   assert not y or all(not (y <= (a-1280)//80 < y+8 and (a-1280)%80 < 36) for a in range(dst,dst+n)),'patch overwrites live stats'
   pixels[dst-1280:dst-1280+n]=raw[source:source+n]
 raise AssertionError('missing loop marker')
if __name__=='__main__':
 profiles={s:frames((O/f'SC{s-14}.DAT').read_bytes()) for s in range(39,81)}
 report={'packed_loops':len(profiles),'live_stats_preserved':True,'emulator':[]}
 if '--emulator' in sys.argv:
  from playable_probe import *
  def put(name,value):cmd(f'WRITE_MEM SRAM {symbols[name]&4095} {value}')
  def region(a,n):return b''.join(bytes(cmd(f'READ_MEM SPIRAM {k} {min(128,a+n-k)}')['values']) for k in range(a,a+n,128))
  try:
   cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200)
   for scene in (39,44,52,53,67):
    put('po_next',scene);cmd('SET_INPUT 0 8 4');run(4);cmd('SET_INPUT 0 0 3');run(3)
    for _ in range(100):
     if var('po_enabled') and not var('po_loading') and var('po_scene')==scene:break
     run(30)
    else:raise AssertionError(('load',scene))
    raw=(O/f'SC{scene-14}.DAT').read_bytes();sequence,duration=profiles[scene];lastage=0;looped=False;seen=set()
    for step in range(20):
     run(35);age=var('po_age',2);due=var('po_anim_due',2);looped|=age<lastage;lastage=age
     if due<=age:continue
     expected=next(p for t,p in reversed(sequence) if t<due)
     actual=region(1280,18560);y=raw[13]
     if y:actual=actual[:y*80]+expected[y*80:(y+8)*80]+actual[(y+8)*80:]
     assert actual==expected,(scene,age,due,'pixels')
     seen.add(actual)
    assert looped and len(seen)>1,(scene,looped,len(seen))
    report['emulator'].append({'scene':scene,'looped':looped,'distinct_frames':len(seen)})
    print(report['emulator'][-1],flush=True)
  finally:cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
 (O/'profile-animation-validation.json').write_text(json.dumps(report,indent=2));print(report)
