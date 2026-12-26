"""Run the original ending foreground with real NMI updates at its waits."""
from pathlib import Path
import hashlib,json,pickle,zlib
from capture_bout_intros import IntroMemory
from screen_capture import CPU,render,NES_RGB,rgb_to_uzebox332
R=Path(__file__).resolve().parents[1];B=R/'build/complete-ending'

def capture():
 B.mkdir(exist_ok=True);path=B/'ending-v2.bin'
 if path.exists():return pickle.loads(zlib.decompress(path.read_bytes()))
 m=IntroMemory();m[0x10]=16;c=CPU(m);c.call(0xaa6e)
 c.pc=0xb757;c.depth=0;tick=0;stage=-1;cards=[];keys={};audio=[];full=None
 def picture():return bytes(rgb_to_uzebox332(NES_RGB[v]) for v in render(m))+bytes(240*8)
 def field():
  nonlocal tick
  m.frame=tick;n=CPU(m);n.a=c.a;n.x=c.x;n.y=c.y;n.p=c.p;n.sp=c.sp
  n.push(0x7f);n.push(0);n.push(n.p);n.pc=0xa008;n.depth=0
  for _ in range(100000):
   n.step()
   if n.pc==0x7f00:break
  else:raise RuntimeError(('ending NMI',tick,hex(n.pc)))
  audio.append(m.apu.state());m.apu.finish_field()
  if stage>=0:
   key=bytes(m[0x480:0x4a0])+bytes(m.ppu[0x2000:0x2800])+bytes(m[0x200:0x300])+bytes(m.banks)+bytes((m[0xa9],m[0x13],m[0x14],m[0x20]))
   if key!=keys.get(stage):
    actual=picture();shade=bytes(m[0x480:0x4a0]);m[0x480:0x4a0]=bytes(range(32))
    shape=render(m)+bytes(240*8);m[0x480:0x4a0]=shade
    cards[stage]['frames'].append((tick,shape,actual,shade));keys[stage]=key
  tick+=1
 for step in range(5000000):
  if c.pc in (0xb789,0xb7e5,0xb856):
   stage+=1;assert stage<12
   full=bytes(m[0x480:0x4a0]);cards.append(dict(start=tick,frames=[],full_palette=full))
  if stage==11 and c.pc==0xb860:
   field()
   if not m[0x4b0] and tick-cards[-1]['start']>=300:break
  if c.pc in (0xaf02,0xaf04):
   count=1 if c.pc==0xaf02 else (c.a or 256)
   for _ in range(count):field()
   lo=c.pop();hi=c.pop();c.pc=((hi<<8)|lo)+1;c.depth-=1
  else:
   assert c.step(),('ending returned',hex(c.pc))
 else:raise RuntimeError(('ending foreground timeout',stage,tick,hex(c.pc)))
 assert len(cards)==12 and all(v['frames'] for v in cards)
 for i,card in enumerate(cards):card['end']=cards[i+1]['start'] if i<11 else tick
 result=dict(cards=cards,fields=tick,audio=audio,events=m.events,rom_sha256=hashlib.sha256((R/'assets/punchout.nes').read_bytes()).hexdigest())
 path.write_bytes(zlib.compress(pickle.dumps(result),9))
 (B/'capture.json').write_text(json.dumps(dict(fields=tick,cards=[dict(start=v['start'],end=v['end'],frames=len(v['frames'])) for v in cards],events=m.events),indent=2)+'\n')
 return result

if __name__=='__main__':
 d=capture();print(json.dumps(json.loads((B/'capture.json').read_text()),indent=2))
