"""Compose clean scrolling scenery with original opaque character pixels.

Like SFA2's row compositor, backgrounds and sprites are distinct inputs. Here
the composition is performed by the asset compiler, retaining the PSC2 runtime.
"""
import struct
from build_bout_intros import changes
from capture_training_layers import composed,capture
from training_parallax import decode_loop


def build(raw,match):
    _,_,base_end=decode_loop(raw)
    source=composed(match)
    background=capture(match)[0]+bytes(240*8)
    fixed=sorted({background[a:a+3] for a in range(0,len(background),3)})
    mapping={t:i for i,t in enumerate(fixed)};palette=fixed+[None]*(256-len(fixed))
    old_pixels=None;old_palette=bytes(768);events=[]
    bg_pixels=bytes(mapping[background[a:a+3]] for a in range(0,len(background),3))
    pool=bytearray()
    for y in range(232):
        row=bg_pixels[y*80:(y+1)*80];doubled=row+row
        if doubled not in pool:pool+=doubled
    initial_pixels=initial_palette=None
    for tick,rgb in source:
        triples=[rgb[a:a+3] for a in range(0,len(rgb),3)];used=set(triples)
        assert len(used)<=256
        if tick==484:
            pixels=initial_pixels;colors=initial_palette
        else:
            for triple in sorted(used):
                if triple in mapping:continue
                slot=next(i for i,v in enumerate(palette) if i>=len(fixed) and v not in used)
                if palette[slot] is not None:del mapping[palette[slot]]
                palette[slot]=triple;mapping[triple]=slot
            colors=bytes(palette[i][c] if palette[i] else 0 for c in range(3) for i in range(256))
            pixels=bytes(mapping[t] for t in triples)
        if old_pixels is None:initial_pixels=pixels;initial_palette=colors
        else:
            commands=[(0x8000+a,bytes(p)) for a,p in changes(old_palette,colors)]
            for y in range(232):
                row=pixels[y*80:(y+1)*80];previous=old_pixels[y*80:(y+1)*80]
                if row==previous:continue
                if row in pool:commands.append((1280+y*80,row))
                else:commands.extend((1280+y*80+a,bytes(p)) for a,p in changes(previous,row))
            events.append((tick,commands))
        old_pixels=pixels;old_palette=colors
    base=bytearray(raw[:base_end]);base[512:1280]=initial_palette;base[1280:19840]=initial_pixels
    offsets={}
    for payload in sorted({p for _,commands in events for _,p in commands},key=lambda p:(-len(p),p)):
        at=pool.find(payload)
        if at<0:at=len(pool);pool+=payload
        offsets[payload]=at
    print('Training layer pool',match,len(base),len(pool),flush=True)
    stream=len(base)+len(pool)
    command_bytes=sum(4+5*len(commands) for _,commands in events)+4
    print('Training layer estimates',match,'command bytes',command_bytes,'total',stream+command_bytes+256,flush=True)
    if stream>=65536:
        return dict(passed=True,prototype_only=True,match=match,
            source_pool_bytes=len(pool),base_bytes=len(base),command_bytes=command_bytes,
            estimated_unaligned_resource_bytes=stream+command_bytes+256,
            current_source_pointer_limit_exceeded=True,fits_128k=False,
            conclusion='Use a runtime layered compositor rather than baking these frame patches.'),source
    encoded=bytearray()
    for tick,commands in events:
        encoded+=struct.pack('<H',tick)
        for dst,payload in commands:encoded+=struct.pack('<HBH',dst,len(payload),len(base)+offsets[payload])
        encoded+=struct.pack('<H',65535)
    encoded+=struct.pack('<HH',484,65533)
    result=base+pool+encoded+bytes(256);result+=bytes((-len(result))%512)
    print('Training layer resource',match,len(result),'commands',len(encoded),flush=True)
    assert len(result)<=131072,len(result)
    struct.pack_into('<I',result,4,len(result));struct.pack_into('<H',result,256,stream)
    result[260:264]=b'RAW1';result[280:284]=b'PRL2'
    return result,source
