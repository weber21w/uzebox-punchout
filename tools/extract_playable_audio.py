"""Run PRG bank 8 offline. Export five original bout tracks as DDS events.

All ROM code stays on the host. Song repeats are detected at UpdateMusicIndex
($8969), not inferred from a possibly repeating phrase or idle RAM counter.
"""
from pathlib import Path
import json,struct
from mini6502 import CPU
from punchout_apu import Apu
R=Path(__file__).resolve().parents[1];O=R/'default/playable';prg=(R/'assets/punchout.nes').read_bytes()[16:131088]
class Memory(list):
 def __init__(self):
  super().__init__([0]*65536);self[0x8000:0xa000]=prg[8*8192:9*8192];self[0xa000:]=prg[13*8192:];self.apu=Apu()
 def __setitem__(self,a,v):
  super().__setitem__(a,v)
  if isinstance(a,int) and 0x4000<=a<=0x4017:self.apu.write(a,v)
def extract(song):
 m=Memory();c=CPU(m);m[0xf2]=song;states=[];loop=None
 for frame in range(16000):
  c.pc=0x8000;c.depth=0
  repeat=False
  for _ in range(10000):
   if c.pc==0x8969 and frame>0:repeat=True
   if not c.step():break
  else:raise ValueError('driver timeout')
  if repeat:
   loop=0;break
  states.append(m.apu.state());m.apu.finish_field()
  if not m[0xf6]:break
 else:raise ValueError(('no end',song))
 return states,loop

def encode(states,loop):
 out=bytearray();previous=bytes(14);i=0
 while i<len(states):
  state=states[i];duration=1
  while i+duration<len(states) and states[i+duration]==state and duration<255:duration+=1
  mask=0x3fff if i==0 else sum(1<<j for j in range(14) if state[j]!=previous[j])
  out+=bytes((duration,mask&255,mask>>8))+bytes(state[j] for j in range(14) if mask>>j&1)
  previous=state;i+=duration
 out+=bytes((0,1 if loop is not None else 0,0))
 return out
if __name__=='__main__':
 blob=bytearray(10);report=[]
 for slot,song in enumerate((31,29,30,6,7)):
  states,loop=extract(song);data=encode(states,loop)
  struct.pack_into('<H',blob,slot*2,len(blob));blob+=data
  report.append(dict(song=song,frames=len(states),loop=loop,bytes=len(data)))
  (O/f'audio-{song}.raw').write_bytes(b''.join(states))
 blob+=bytes(17) # bounded prefetch at the final record
 (O/'audio.bin').write_bytes(blob);(O/'audio-report.json').write_text(json.dumps(report,indent=2))
 print('Audio bytes',len(blob),report,flush=True)
