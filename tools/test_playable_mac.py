"""Check generated Mac blitters against ROM pixels and their raster budget."""
from pathlib import Path
import json,re
from build_animation_demo import mac_background
from build_spi_fight_assets import Renderer,extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
lines=(O/'PlayableMode/mac_rows.inc').read_text().splitlines();labels={};ops=[];row_labels=[]
for line in lines:
 s=line.strip()
 if s.endswith(':'):labels[s[:-1]]=len(ops)
 elif s.startswith('.word pm('):row_labels.append(s[9:-1])
 elif s and not s.startswith('.'):ops.append(s)
def decode(label):
 pc=labels[label];stack=[];cycles=0;pixels=[1]*32;colors={16:0,17:114,18:255,19:183,20:23}
 for _ in range(1000):
  op=ops[pc];pc+=1
  if op.startswith('std '):
   x,reg=map(int,re.match(r'std Y\+(\d+),r(\d+)',op).groups());pixels[x]=colors[reg];cycles+=2
  elif op=='nop':cycles+=1
  elif op.startswith('rjmp '):pc=labels[op[5:]];cycles+=2
  elif op.startswith('jmp '):pc=labels[op[4:]];cycles+=3
  elif op.startswith('rcall '):stack.append(pc);pc=labels[op[6:]];cycles+=3
  elif op.startswith('call '):stack.append(pc);pc=labels[op[5:]];cycles+=4
  elif op=='ret':
   cycles+=4
   if not stack:return bytes(pixels),cycles+3
   pc=stack.pop()
  else:raise AssertionError(op)
 raise AssertionError('blitter loop')
row_labels=['po_mac_row_'+str(row) for row,x in json.loads((O/'mac-descriptors.json').read_text())]
cache={label:decode(label) for label in set(row_labels)}
assert all(c==80 for _,c in cache.values())
assert cache[row_labels[0]][0]==bytes([1])*32, "Offscreen rows must use the transparent blitter"
r=read_ines(R/'assets/punchout.nes');base=extract_background(r.prg);pal=read_fight_profiles(r.prg)[0].masked
checked=0
for m in json.loads((O/'mac-animation.json').read_text())['poses']:
 bg=base
 for pose in m['pose'] if isinstance(m['pose'],list) else [m['pose']]:
  if pose==4:bg,_=mac_background(r,bg,2)
  bg,h=mac_background(r,bg,pose)
 _,pix,_=Renderer(r.chr_rom,bg).render(bytes([248])*256,5,h&31)
 occupied={y:[x for x in range(60,216) if pix[y][x] and pal[pix[y][x]]!=pal[0]] for y in range(81,224)}
 if not any(occupied.values()):
  assert cache[row_labels[m["start"]]][0]==bytes([1])*32
  continue
 top=min(y for y,v in occupied.items() if v)
 for row in range(m['height']):
  y=top+row;used=occupied[y];x=min(used) if used else 96
  expected=bytes(rgb_to_uzebox332(NES_RGB[pal[pix[y][px]]]) if px in used else 1 for px in range(x,x+32))
  if isinstance(m['pose'],list) and len(m['pose'])>1 and y<190:expected=bytes(255 if c==114 else c for c in expected)
  assert cache[row_labels[m['start']+row]][0]==expected,(m['pose'],row)
  checked+=1
report=dict(passed=True,poses=len(json.loads((O/"mac-animation.json").read_text())["poses"]),rows=checked,unique_rows=len(cache),cycles=80)
exhausted=next(m for m in json.loads((O/'mac-animation.json').read_text())['poses'] if m['pose']==4)
assert exhausted['origin']==158 and exhausted['height']==57,exhausted
report['tired_partial_pose_preserved']=True
(O/'mac-animation-validation.json').write_text(json.dumps(report,indent=2));print(report)
