"""Original OAM opacity and clean scenery for the training composition tools."""
from functools import lru_cache
from screen_capture import Memory,CPU,render,NES_RGB,rgb_to_uzebox332

# $BA74 installs two rows of eight foreground fence sprites. These belong
# to the moving scenery, rather than to the stationary Doc/Mac actors.
FENCE_SPRITES=range(27,43)
# In the offline setup snapshot, post shafts sit three pixels right of the
# unscrolled nametable bases. Normalize the captured scenery only;
# the original Doc/Mac screen coordinates stay unchanged.
FENCE_X_ADJUST=-3

# Travel per 80-job loop. Water periods are 8/16 pixels, so these totals
# return every row to the same texture phase at the loop seam. Triplet steps
# preserve the existing encoded artwork; the posts begin at source row 139.
WATER_TOP=126
WATER_END=139
WATER_TRAVEL=(240,264,288,288,336,336,384,384,432,432,480,480,480)


def scroll_pixels(y,phase):
    if WATER_TOP<=y<WATER_END:
        return (phase*WATER_TRAVEL[y-WATER_TOP]//240*3)%240
    return (phase*(3 if y<WATER_TOP else 6))%240


@lru_cache(None)
def capture(match):
    m=Memory();m[0x10]=16;m[1]=match;c=CPU(m)
    c.call(0xaae5);c.call(0xab4e)
    m[6]=1;m[0x3d3]=0;m[0]=254;m[8]=m[9]
    c.call(0xba74,maxsteps=500000)
    oam=bytes(m[0x200:0x300])
    for i in FENCE_SPRITES:
        y,tile,attr,x=oam[i*4:i*4+4]
        assert (y,tile,attr,x)==(143 if i<35 else 151,192 if i<35 else 203,3,27+32*((i-27)%8))
    for i in range(64):
        if i not in FENCE_SPRITES:m[0x200+i*4]=248
        else:m[0x203+i*4]=(m[0x203+i*4]+FENCE_X_ADJUST)&255
    background=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in render(m))
    m[0x200:0x300]=oam
    frames=[];cache={}
    for tick in range(481):
        if tick:m[0x1e]=tick&255;c.call(0xbe1a)
        if tick%4:continue
        key=bytes(m[0x480:0x4a0])+bytes(m.banks)+bytes([m[0xa9]])+b''.join(
            bytes(m[a:a+4]) for a in range(0x200,0x300,4) if m[a]<232)
        if key not in cache:
            fence_y=[m[0x200+i*4] for i in FENCE_SPRITES]
            for i in FENCE_SPRITES:m[0x200+i*4]=248
            pixels,mask=render(m,capture_mask=True)
            for i,y in zip(FENCE_SPRITES,fence_y):m[0x200+i*4]=y
            cache[key]=(bytes(rgb_to_uzebox332(NES_RGB[v]) for v in pixels),mask)
        frames.append((tick,*cache[key]))
    return background,frames


def composed(match):
    background,characters=capture(match)
    frames=[]
    states={tick:(rgb,mask) for tick,rgb,mask in characters}
    rgb,mask=states[0]
    for tick in sorted(set(states)|set(range(6,481,6))|{484}):
        rgb,mask=states.get(tick,(rgb,mask))
        phase=(tick//6)%80
        # Sprite-zero split is at NES y=133, cropped screen y=125. The
        # skyline's black foundation must stay with its upper band.
        frame=bytearray(background)
        for y in range(224):
            shift=scroll_pixels(y,phase)
            row=background[y*240:(y+1)*240]
            frame[y*240:(y+1)*240]=row[-shift:]+row[:-shift] if shift else row
        for at,opaque in enumerate(mask):
            if opaque:frame[at]=rgb[at]
        frame+=bytes(240*8)
        if tick==484:frame[:]=frames[0][1]
        frames.append((tick,bytes(frame)))
    return frames
