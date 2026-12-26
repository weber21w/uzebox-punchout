"""Water depth ramp, seamless loop, and fixed post/character placement."""
from pathlib import Path
import hashlib,json
from capture_training_layers import capture,scroll_pixels,WATER_TOP,WATER_END,WATER_TRAVEL

R=Path(__file__).resolve().parents[1];O=R/'default/training-runtime'
assert list(WATER_TRAVEL)==sorted(WATER_TRAVEL)
assert WATER_TRAVEL[0]==240 and WATER_TRAVEL[-1]==480
for match in (2,6):
    background,actors=capture(match)
    for y in range(WATER_TOP,WATER_END):
        row=background[y*240:(y+1)*240];shift=scroll_pixels(y,80)
        assert (row[-shift:]+row[:-shift] if shift else row)==row,('loop seam',match,y,shift)
        assert all(not any(mask[y*240:(y+1)*240]) for _,_,mask in actors)
    for phase in range(81):
        assert all(scroll_pixels(y,phase)==phase*3%240 for y in range(WATER_TOP))
        assert all(scroll_pixels(y,phase)==phase*6%240 for y in range(WATER_END,224))
report=dict(passed=True,water_rows=[WATER_TOP,WATER_END-1],
    progressively_faster_toward_viewer=True,loop_seam_exact=True,
    skyline_posts_and_pavement_timing_unchanged=True,
    pixels_per_job=[distance/80 for distance in WATER_TRAVEL],
    elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
    cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'training-water-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
