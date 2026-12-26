"""Measure unclamped original-ROM Bull charge geometry after native fight setup."""
from capture_bout_intros import IntroMemory,CPU,R,render
from PIL import Image
import json
m=IntroMemory();m[0x10]=16;m[1]=6;c=CPU(m);c.call(0xaae5);m[6]=1;c.call(0xab58,maxsteps=500000);m[0xa09a:0xa09b]=b'\x60';m[4]=255;m[0x1c]=m[0x1d]=0;m[0x11]=30
samples=[];requested=False;visible=[];lowest=240
for frame in range(2000):
 m.frame=frame
 if frame==3:m[0x22]=1;m[0x1b]=129
 if m[0x300]==1 and m[0x90]==1 and not requested:m[0x90]=0x99;requested=True
 c.push(0x7f);c.push(0);c.push(c.p);c.pc=0xa008;c.depth=0
 for steps in range(100000):
  c.step()
  if c.pc==0x7f00:break
 else:raise RuntimeError(hex(c.pc))
 if requested:
  ys=[m[a]+1 for a in range(0x20c,0x300,4) if m[a]<239]
  if ys:
   samples.append(dict(frame=frame,top=min(ys),base_y=m[0xb1],state=m[0x90],selector=m[0xa1]))
   if min(ys)<lowest:
    lowest=min(ys);picture=render(m);oam=m[0x20c:0x300];m[0x20c:0x300]=bytes([248])*244;background=render(m);m[0x20c:0x300]=oam
    differences=[i//240 for i,(a,b) in enumerate(zip(picture,background)) if a!=b]
    visible.append(dict(frame=frame,raw_top=lowest,visible_top=min(differences) if differences else None))
    im=Image.new('RGB',(240,232));im.putdata([((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85) for v in picture]);im.save(R/'default/playable/bull-highest-original.png')
  if len(samples)>10 and (m[0x90]&127)==1:break
report=dict(limitation='Forced state diagnostic, not a naturally scheduled charge; full foreground fight loop is not emulated. Do not infer a normal-play clipping boundary from this trace.',fixture='Original NMI; request Bull charge state 0x19 after intro and native idle',minimum_sprite_top=min(s['top'] for s in samples),first=samples[:5],highest=[s for s in samples if s['top']==min(x['top'] for x in samples)][:5],frames=len(samples),visible_measurements=visible)
(R/'default/playable/bull-height.json').write_text(json.dumps(report,indent=2));print(report)
