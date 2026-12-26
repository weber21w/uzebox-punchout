#!/usr/bin/env python3
"""Seeded exact patch round trips, interleaved channels, and malformed streams."""
import random,struct
from native_pose_patch import patch,apply


def main():
    rng=random.Random(0x50415440);cases=0;modes=set()
    for height in (1,2,8,64,148,149):
        for _ in range(512):
            before=rng.randbytes(height*3);after=bytearray(before)
            for _ in range(rng.randrange(1,10)):
                channel=rng.randrange(3);start=rng.randrange(height);end=rng.randrange(start+1,height+1);delta=rng.randrange(1,256)
                for row in range(start,end):
                    index=row*3+channel;after[index]=(after[index]+delta)&255
            for _ in range(rng.randrange(20)):
                after[rng.randrange(len(after))]=rng.randrange(256)
            coded=patch(before,after);assert apply(before,coded)==bytes(after)
            at=0
            while True:
                word,count=struct.unpack_from('<HB',coded,at);at+=3
                if word==65535:break
                mode=word>>9;modes.add(mode);at+=1 if mode&1 else count
            cases+=1
    # Explicitly cover the parser's contiguous addition form too.
    before=bytes(range(30));coded=struct.pack('<HB',0x200|4,7)+b'\xff\xff\xff\0'
    expected=bytearray(before)
    for i in range(4,11):expected[i]=(expected[i]-1)&255
    assert apply(before,coded)==expected
    invalid=[b'',b'\xff\xff\1',b'\xff\xff\0x',struct.pack('<HB',0x800,1)+b'\0',
             struct.pack('<HB',0x600|29,2)+b'\1',struct.pack('<HB',0,0),struct.pack('<HB',0x400,2)+b'\1']
    for data in invalid:
        try:apply(before,data)
        except AssertionError:pass
        else:raise AssertionError(('Accepted malformed patch',data.hex()))
    assert {0,2,3}<=modes,modes
    print('PASS',cases,'seeded descriptor patch round trips; all4 opcodes and',len(invalid),'malformed streams')


if __name__=='__main__':main()
