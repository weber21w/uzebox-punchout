"""Show the cropped runtime artwork at the measured publication cadence."""
from pathlib import Path
import json
from PIL import Image
from capture_training_layers import capture,scroll_pixels
from build_training_runtime_assets import TOP,HEIGHT

R=Path(__file__).resolve().parents[1];O=R/'default/training-runtime'
validation=json.loads((O/'training-runtime-emulator-validation.json').read_text())
for match,name,resource in ((2,'day',22),(6,'night',23)):
    background,frames=capture(match);characters={t:(rgb,mask) for t,rgb,mask in frames}
    measured=next(s for s in validation['scenes'] if s['resource']==resource)['all_publish_field_intervals']
    pictures=[]
    for tick in range(0,480,6):
        rgb,mask=characters[tick//4*4];frame=bytearray()
        for y in range(TOP,TOP+HEIGHT):
            row=background[y*240:(y+1)*240];shift=scroll_pixels(y,tick//6)
            row=bytearray(row[-shift:]+row[:-shift] if shift else row)
            for x in range(240):
                if mask[y*240+x]:row[x]=rgb[y*240+x]
            frame+=row
        im=Image.new('RGB',(240,HEIGHT));im.putdata([
            ((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85) for v in frame])
        pictures.append(im)
    durations=[round(sum(measured)/len(measured)*1000/60)]+[round(n*1000/60) for n in measured]
    assert len(durations)==len(pictures)
    pictures[0].save(O/f'training-{name}-runtime.gif',save_all=True,append_images=pictures[1:],
        duration=durations,loop=0)
    pictures[0].save(O/f'training-{name}-runtime.png')
    print(name,'frames',len(pictures),'average fps',60*len(measured)/sum(measured),flush=True)
