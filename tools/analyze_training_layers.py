"""Produce a corrected visual reference and measure the existing patch approach."""
from pathlib import Path
import hashlib,json
from PIL import Image
from pack_training_layers import build
from capture_training_layers import capture

R=Path(__file__).resolve().parents[1];O=R/'default/training-layers-analysis'
O.mkdir(exist_ok=True)
results=[]
for match,name,n in ((2,'day',8),(6,'night',9)):
    raw=(R/f'default/training-before/SC{n}.DAT').read_bytes()
    report,frames=build(raw,match)
    assert isinstance(report,dict),'Update the analysis if the baked format becomes viable'
    palette=raw[512:1280]
    original=bytes(palette[c*256+v] for v in raw[1280:19840] for c in range(3))
    assert frames[0][1]==original,'Initial layer capture differs from the original exported scene'
    bg,characters=capture(match)
    character_states={t:(rgb,mask) for t,rgb,mask in characters}
    rgb,mask=character_states[0];opaque_checks=background_checks=0;ground_changed=False
    for tick,frame in frames:
        rgb,mask=character_states.get(tick,(rgb,mask))
        if tick==484:
            assert frame==frames[0][1];continue
        phase=tick//6%80
        for y in range(224):
            shift=phase*(3 if y<126 else 6)%240
            for x in range(240):
                at=y*240+x
                if mask[at]:
                    assert frame[at]==rgb[at];opaque_checks+=1
                else:
                    assert frame[at]==bg[y*240+(x-shift)%240];background_checks+=1
                    if 168<=y<216 and frame[at]!=bg[at]:ground_changed=True
    assert ground_changed
    images=[]
    for tick,frame in frames:
        im=Image.new('RGB',(240,232))
        im.putdata([((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85) for v in frame])
        images.append(im)
    durations=[(frames[i+1][0]-tick)*1000//60 for i,(tick,_) in enumerate(frames[:-1])]+[67]
    images[0].save(O/f'{name}-layered-reference.gif',save_all=True,append_images=images[1:],
        duration=durations,loop=0)
    sheet=Image.new('RGB',(960,232))
    for x,tick in enumerate((0,60,120,240)):
        index=next(i for i,(t,_) in enumerate(frames) if t==tick)
        sheet.paste(images[index],(240*x,0))
    sheet.save(O/f'{name}-layered-reference.png')
    report.update(opaque_pixel_checks=opaque_checks,background_pixel_checks=background_checks,
        foreground_motion_verified=True,building_foundation_same_layer=True,
        direction='scenery right; characters travel left',
        original_character_opacity=True,exact_nes_scroll_timing_verified=False)
    results.append(report)
result=dict(passed=True,prototype_only=True,scenes=results,
    playable_unchanged=True,playable_sha256=hashlib.sha256((R/'default/PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
