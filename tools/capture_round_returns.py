"""Capture later-round entrances from the original ROM into isolated assets.

This does not change the cartridge. Preserve a supplied intermission snapshot
when provided; a synthetic full-health setup is useful only for asset sizing.
The snapshot must be taken immediately before the original $AB58 ring setup.
"""
from pathlib import Path
import argparse,json,pickle,zlib,hashlib
from capture_bout_intros import IntroMemory,CPU,render

R=Path(__file__).resolve().parents[1]
def capture(match,round_number,snapshot=None,on_frame=None):
 m=IntroMemory();m[0x10]=16;m[1]=match;c=CPU(m);c.call(0xaae5)
 if snapshot is not None:m[:2048]=snapshot
 m[1]=match;m[6]=round_number;c.call(0xab58,maxsteps=500000)
 m[0xa09a:0xa09b]=b'\x60';m[4]=255;m[0x1c]=m[0x1d]=0;m[0x11]=30
 frames=[];audio=[];states=[];clock_start=None;last=None
 for tick in range(1800):
  m.frame=tick
  if tick==3:m[0x22]=1;m[0x1b]=129
  c.push(0x7f);c.push(0);c.push(c.p);c.pc=0xa008;c.depth=0
  for _ in range(100000):
   c.step()
   if c.pc==0x7f00:break
  else:raise RuntimeError(('NMI timeout',match,round_number,tick))
  audio.append(m.apu.state());m.apu.finish_field()
  states.append(bytes(m[:2048]))
  if tick>=4 and (tick%4==0 or clock_start is not None):
   raw=render(m)
   if raw!=last:
    frames.append((tick,raw));last=raw
    if on_frame is not None:on_frame(tick,m)
  if tick>10 and m[0x300]==1:
   if clock_start is None:clock_start=tick
   if m[0x50]==m[0x90]==0x81 and m[0x51]==0x80 and not m[0x91]:break
 else:raise RuntimeError(('No handoff',match,round_number))
 frames.append((tick+1,None))
 return dict(match=match,round=round_number,frames=frames,audio=audio,events=m.events,
  duration=tick+1,clock_start=clock_start,handoff_ram=bytes(m[:2048]),states=states,
  synthetic_entry=snapshot is None)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--match',type=int,default=0)
 p.add_argument('--round',type=int,choices=(2,3),default=2)
 p.add_argument('--snapshot',type=Path);p.add_argument('--output',type=Path,default=R/'build/round-return-prototype')
 a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
 snapshot=a.snapshot.read_bytes() if a.snapshot else None
 if snapshot is not None:assert len(snapshot)==2048
 d=capture(a.match,a.round,snapshot);tag=f'm{a.match:02}-r{a.round}'
 (a.output/(tag+'.bin')).write_bytes(zlib.compress(pickle.dumps(d),9))
 (a.output/(tag+'.ram')).write_bytes(b''.join(d['states']))
 from PIL import Image
 thumbs=[]
 for time,raw in d['frames'][:-1]:
  im=Image.new('RGB',(240,232));im.putdata([((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85) for v in raw]);thumbs.append(im)
 thumbs[0].save(a.output/(tag+'.gif'),save_all=True,append_images=thumbs[1:],duration=[(d['frames'][i+1][0]-d['frames'][i][0])*1000//60 for i in range(len(thumbs))],loop=0)
 report={k:d[k] for k in ('match','round','duration','clock_start','events','synthetic_entry')}
 report.update(frames=len(thumbs),handoff_sha256=hashlib.sha256(d['handoff_ram']).hexdigest(),scope=__doc__.strip())
 (a.output/(tag+'.json')).write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
