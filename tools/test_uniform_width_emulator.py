from pathlib import Path
import sys
from PIL import Image
R=Path(r'C:/uzebox-master/demos/PunchOut');sys.path.insert(0,str(R/'tools'))
from playable_probe import *
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 2');run(2)
def put(n,v):cmd(f'WRITE_MEM SRAM {symbols[n]&4095} {v}')
cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200);press(4);run(300);assert var('po_enabled') and not var('po_loading'),state()
cmd(f'SCREENSHOT {O/"uniform-fight.png"}')
put('po_scene',14);put('po_scene_palette',1);put('po_anim',0);cmd(f'WRITE_MEM SRAM {(symbols["po_anim"]+1)&4095} 0 0');put('po_duration',0)
for a in (256,512,768):cmd(f'WRITE_MEM SRAM {a} 216')
for a in range(1280,19840,128):cmd(f'WRITE_MEM SPIRAM {a} '+' '.join(['0']*min(128,19840-a)))
run(3);cmd(f'SCREENSHOT {O/"uniform-scene.png"}')
bounds={}
for name in ('fight','scene'):
 im=Image.open(O/f'uniform-{name}.png').convert('RGB');row=[im.getpixel((x,110)) for x in range(im.width)]
 from collections import Counter
 color=Counter(v for v in row if v!=(0,0,0)).most_common(1)[0][0];xs=[x for x,v in enumerate(row) if v==color];bounds[name]=(min(xs),max(xs));print(name,color,*bounds[name])
assert bounds['fight']==bounds['scene'],bounds
import json
(O/'uniform-width-validation.json').write_text(json.dumps(dict(passed=True,bounds=bounds),indent=2))
cmd('PAUSE');cmd('EMU_SET frame_limiter 1')


