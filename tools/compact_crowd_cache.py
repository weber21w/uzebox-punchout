"""Native composites for recurring centered, low opponent poses."""
import struct
from probe_128k_handoff_prep import pose_pixels
from probe_128k_live_crowd import expected
from probe_128k_round_buffers import resource

ADDRESS=101888
POSES=(0,1,33,34,35)
TOPS=(31,32,35,39,43)
DIRECTORY_BYTES=36*13*2


def packet(cartridge,ring,*,late=False):
    fight,crowd=resource(cartridge,11),resource(cartridge,107)
    height=fight[12]
    data=bytearray(DIRECTORY_BYTES)
    entries=[]
    for pose in POSES:
        sprite=pose_pixels(fight,pose)
        first,last=crowd[64+pose*2:66+pose*2]
        for top in TOPS:
            rendered,profile=expected(fight,crowd,ring,pose,top,0,0)
            start=len(data)
            struct.pack_into('<H',data,(pose*13+top-31)*2,(ADDRESS+start)&65535)
            for row in range(32):
                y=row+48-top
                if first<=y<last:
                    left=(sprite[height*32+y]+24)//3
                    assert 0<left and left+22<=80
                    data.append(left)
                    data.extend(rendered[row*80+left:row*80+left+22])
                else:data.append(0)
            entries.append(dict(pose=pose,top=top,offset=start,bytes=len(data)-start,profile=profile))
    data.extend(bytes((-len(data))%512))
    assert len(data)<=12288 and ADDRESS+len(data)<=114176
    if late:
        extra=bytearray()
        for pose in (3,2):
            top=31;sprite=pose_pixels(fight,pose)
            first,last=crowd[64+pose*2:66+pose*2]
            rendered,profile=expected(fight,crowd,ring,pose,top,0,0)
            start=len(extra)
            struct.pack_into('<H',data,pose*13*2,(122880+start)&65535)
            for row in range(32):
                y=row+48-top
                if first<=y<last:
                    left=(sprite[height*32+y]+24)//3
                    assert 0<left and left+22<=80
                    extra.append(left);extra.extend(rendered[row*80+left:row*80+left+22])
                else:extra.append(0)
            entries.append(dict(pose=pose,top=top,address=122880+start,bytes=len(extra)-start,profile=profile))
        extra.extend(bytes((-len(extra))%512))
        assert len(extra)<=1536
        return bytes(data),entries,bytes(extra)
    return bytes(data),entries


def shared_packet(cartridge,ring):
    """Alias identical complete strips, retaining the existing row format."""
    main,entries,extra=packet(cartridge,ring,late=True)
    data=bytearray(DIRECTORY_BYTES);unique={};shared=[]
    for entry in entries:
        if 'address' in entry:
            start=entry['address']-122880;strip=extra[start:start+entry['bytes']]
        else:
            start=entry['offset'];strip=main[start:start+entry['bytes']]
        if strip not in unique:
            unique[strip]=len(data);data.extend(strip)
        offset=unique[strip]
        struct.pack_into('<H',data,(entry['pose']*13+entry['top']-31)*2,(ADDRESS+offset)&65535)
        shared.append(dict(pose=entry['pose'],top=entry['top'],offset=offset,bytes=len(strip),profile=entry['profile']))
    data.extend(bytes((-len(data))%512))
    assert len(unique)==21 and len(data)==10240 and ADDRESS+len(data)==112128
    return bytes(data),shared


def punch_packet(cartridge,ring):
    """Exact strips for native head recoil and diagonal star recoil positions."""
    fight,crowd=resource(cartridge,11),resource(cartridge,107);data=bytearray(20)
    keys=[(7,t,0) for t in range(60,64)]+[(26,t,t-54) for t in range(51,62,2)]
    for i,(pose,top,x) in enumerate(keys):
        sprite=pose_pixels(fight,pose);first,last=crowd[64+pose*2:66+pose*2]
        rendered,_=expected(fight,crowd,ring,pose,top,x,0)
        struct.pack_into('<H',data,i*2,54016+len(data))
        for row in range(32):
            y=row+48-top
            if first<=y<last:
                left=(sprite[4480+y]+24+x)//3
                assert left>0 and left+22<=80
                data.append(left);data.extend(rendered[row*80+left:row*80+left+22])
            else:data.append(0)
    assert len(data)<5984
    return bytes(data)
