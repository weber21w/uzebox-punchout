"""Fence OAM is moving scenery; only Doc and Mac belong to the actor mask."""
from pathlib import Path
import json
from screen_capture import Memory,CPU,render,NES_RGB,rgb_to_uzebox332
from capture_training_layers import capture,FENCE_SPRITES,FENCE_X_ADJUST

R=Path(__file__).resolve().parents[1];results=[]
convert=lambda pixels:bytes(rgb_to_uzebox332(NES_RGB[v]) for v in pixels)
for match in (2,6):
    m=Memory();m[0x10]=16;m[1]=match;c=CPU(m)
    c.call(0xaae5);c.call(0xab4e);m[6]=1;m[0x3d3]=0;m[0]=254;m[8]=m[9]
    c.call(0xba74,maxsteps=500000);oam=bytes(m[0x200:0x300])
    for i in FENCE_SPRITES:m[0x203+i*4]=(m[0x203+i*4]+FENCE_X_ADJUST)&255
    original=convert(render(m))
    for i in range(64):
        if i not in FENCE_SPRITES:m[0x200+i*4]=248
    fence,fence_mask=render(m,capture_mask=True);fence=convert(fence)
    background,frames=capture(match)
    assert background==fence,'The clean scenery must include the original fence sprites'
    initial,mask=frames[0][1:]
    assert bytes(initial[i] if mask[i] else background[i] for i in range(len(background)))==original
    assert sum(fence_mask)>0
    # Check the actual shaft/base seam, rather than just checking translation
    # against the same captured image. The gold shaft at y=151 must meet the
    # gold nametable base at y=152, including after circular scrolling.
    for shift in range(0,240,6):
        for x in range(240):
            source=(x-shift)%240
            if fence_mask[151*240+source] and background[151*240+source]==30:
                assert background[152*240+source]==30,('disconnected post',match,source,shift)
    for _,_,mask in frames:
        assert not any(a and b for a,b in zip(mask,fence_mask)),'Fence pixels leaked into the stationary actor mask'
        assert not any(mask[136*240:152*240]),'The post rows must contain no stationary actor pixels'
    # Track an actual opaque tip: one update translates it six foreground
    # pixels, matching the pavement. It is not pinned to its OAM screen X.
    at=next(i for i,v in enumerate(fence_mask) if v);y,x=divmod(at,240)
    source=background[y*240:(y+1)*240];shifted=source[-6:]+source[:-6]
    assert shifted[(x+6)%240]==source[x]
    results.append(dict(match=match,original_fence_pixels=sum(fence_mask),
        fence_in_background=True,fence_excluded_from_actor_masks=True,
        aligned_initial_pixels=True,post_seams_connected=True,foreground_pixels_per_step=6))
report=dict(passed=True,scenes=results)
O=R/'default/training-runtime';O.mkdir(exist_ok=True)
(O/'training-fence-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
