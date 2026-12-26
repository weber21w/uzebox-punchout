"""Build program-independent native crowd records for immutable asset seeds."""
import struct
from probe_128k_round_buffers import resource
from probe_128k_handoff_prep import pose_pixels
from probe_128k_live_crowd import expected


def record(cartridge,match,pose,top,x,ring):
    fight=resource(cartridge,match);crowd=resource(cartridge,96+match)
    rendered,profile=expected(fight,crowd,ring,pose,top,x,0)
    sprite=pose_pixels(fight,pose);height=fight[12]
    bounds=bytearray(64);payload=bytearray();replayed=bytearray(ring[3840:6400])
    for row in range(32):
        sy=row+48-top;left=count=0
        if 0<=sy<height:
            packed=sprite[sy*32:sy*32+32];begin=0;end=32
            while begin<end and not packed[begin]:begin+=1
            while end>begin and not packed[end-1]:end-=1
            if end>begin:
                sx=sprite[height*32+sy]+24+x+begin*2
                assert 0<=sx<240
                left=sx//3;right=min(sx+(end-begin)*2,240);count=(right+2)//3-left
        assert 0<=left<=80 and 0<=count<=23 and left+count<=80
        bounds[row*2:row*2+2]=bytes((left,count))
        data=rendered[row*80+left:row*80+left+count];payload+=data
        replayed[row*80+left:row*80+left+count]=data
    assert replayed==rendered,(match,pose,top,x)
    head=bytes((165,pose,x&255,top&255,(top>>8)&255,profile,0,128))
    packet=head+bounds+payload
    assert len(packet)<=1024
    return packet,dict(pose=pose,top=top,x=x,profile=profile,bytes=len(packet))
