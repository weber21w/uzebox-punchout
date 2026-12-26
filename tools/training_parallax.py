"""Add two lossless, triplet-aligned scenery layers to the training OAM loop.

The upper 152 rows contain scenery only. Keep the characters and pavement
below that boundary untouched. The existing PSC2 patch player does all playback.
"""
import struct
from build_bout_intros import changes


def decode_loop(raw):
    first=bytes(raw[1280:19840]);frame=bytearray(first)
    at=struct.unpack_from('<H',raw,256)[0];frames=[];sources=[]
    while True:
        tick=struct.unpack_from('<H',raw,at)[0];at+=2
        while True:
            dst=struct.unpack_from('<H',raw,at)[0];at+=2
            if dst==65533:
                assert frame==first
                return first,frames,min(sources)
            if dst==65535:
                frames.append((tick,bytes(frame)));break
            assert 1280<=dst<19840
            n,src=struct.unpack_from('<BH',raw,at);at+=3
            assert 0<n<=128 and dst+n<=19840 and src+n<=len(raw)
            frame[dst-1280:dst-1280+n]=raw[src:src+n];sources.append(src)


def add_parallax(raw):
    assert raw[280:284]!=b'PRL1','Training scene already has parallax'
    first,characters,pool_base=decode_loop(raw)
    assert characters[-1][0]==484
    # No character pixel may be moved with a background band.
    assert all(frame[:152*80]==first[:152*80] for _,frame in characters)
    states=dict(characters);current=first;frames=[]
    for tick in sorted(set(states)|set(range(6,481,6))):
        current=states.get(tick,current);frame=bytearray(current)
        phase=(tick//6)%80
        for start,end,speed in ((0,124,1),(124,152,2)):
            shift=(phase*speed)%80
            for y in range(start,end):
                row=first[y*80:(y+1)*80]
                frame[y*80:(y+1)*80]=row[shift:]+row[:shift]
        # Four-field hold after completing the 240-pixel far-layer cycle.
        if tick==484:frame[:]=first
        frames.append((tick,bytes(frame)))
    # Strip the old patch pool/commands; audio and framebuffer remain intact.
    base=bytearray(raw[:pool_base]);base[256:258]=bytes(2)
    # Store each distinct scenery row twice. Any circular shift is then one
    # contiguous 80-byte source, shared by every animation event using that row.
    pool=bytearray();locations={}
    for y in range(152):
        row=first[y*80:(y+1)*80]
        if row not in locations:
            doubled=row+row;at=pool.find(doubled)
            if at<0:at=len(pool);pool+=doubled
            locations[row]=at
    events=[];old=first
    for tick,frame in frames:
        commands=[]
        for y in range(152):
            row=frame[y*80:(y+1)*80]
            if row==old[y*80:(y+1)*80]:continue
            original=first[y*80:(y+1)*80]
            shift=(original+original).find(row)
            assert 0<=shift<80
            commands.append((1280+y*80,80,len(base)+locations[original]+shift))
        for offset,payload in changes(old[152*80:],frame[152*80:]):
            at=pool.find(payload)
            if at<0:at=len(pool);pool+=payload
            commands.append((1280+152*80+offset,len(payload),len(base)+at))
        events.append((tick,commands));old=frame
    stream=len(base)+len(pool);assert stream<65536,stream
    encoded=bytearray()
    for tick,commands in events:
        encoded+=struct.pack('<H',tick)
        for command in commands:encoded+=struct.pack('<HBH',*command)
        encoded+=struct.pack('<H',65535)
    encoded+=struct.pack('<HH',frames[-1][0],65533)
    result=base+pool+encoded+bytes(256)
    result+=bytes((-len(result))%512)
    assert len(result)<=131072,len(result)
    struct.pack_into('<I',result,4,len(result))
    struct.pack_into('<H',result,256,stream)
    result[260:264]=b'RAW1'
    result[280:284]=b'PRL1'
    return result,frames
