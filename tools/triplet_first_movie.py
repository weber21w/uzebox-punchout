"""Read every original first-round intro commit without changing its clock."""
import struct
from compact_bout_intros import packed_length
from resident_lz import unpack


def original_frames(raw):
    assert raw[:4]==b'PSC2' and raw[280:284]==b'HUD3'
    start=struct.unpack_from('<H',raw,256)[0]
    count=struct.unpack_from('<H',raw,270)[0]*256
    stream=unpack(raw[start:start+packed_length(raw[start:],count)],count)
    pixels=bytearray(raw[1280:16640]);palette=bytearray(raw[512:1280])
    frames=[(0,bytes(pixels),bytes(palette))];at=0
    while True:
        due=struct.unpack_from('<H',stream,at)[0];at+=2;previous=0
        if stream[at]==255:
            assert due>=frames[-1][0]
            return frames,due
        while stream[at]:
            n,delta=struct.unpack_from('<BH',stream,at);at+=3
            dst=(previous+delta)&65535;data=stream[at:at+n];at+=n;previous=(dst+n)&65535
            assert len(data)==n
            if dst&32768:
                dst&=32767;assert dst+n<=768
                palette[dst:dst+n]=data
            else:
                assert 1280<=dst and dst+n<=16640
                pixels[dst-1280:dst-1280+n]=data
        at+=1;assert due>=frames[-1][0]
        frames.append((due,bytes(pixels),bytes(palette)))
