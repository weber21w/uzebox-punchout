"""Exact descriptor patches, including interleaved-channel and addition runs.

Row commands are (address-low,address-high,x/flags). A change to x alone should
not require rewriting both address bytes at every row. Word bits9..10 select
literal/add and stride1/3; low9 bits are the command-byte offset. FFFF,0 ends.
"""
import struct
from native_pose_delta import patch as contiguous_patch


def patch(parent,target):
    assert len(parent)==len(target) and len(target)%3==0 and 0<len(target)<=447
    result=bytearray()
    for channel in range(3):
        before=parent[channel::3];after=target[channel::3]
        dirty=[i for i,(x,y) in enumerate(zip(before,after)) if x!=y]
        n=len(dirty);dp=[0]*(n+1);choices=[None]*n;run_end=[0]*n;best_literal=None
        for k in range(n-1,-1,-1):
            first=dirty[k];candidate=(dp[k+1]+first,k)
            if best_literal is None or candidate<best_literal:best_literal=candidate
            literal_cost=best_literal[0]+4-first;last=dirty[best_literal[1]]
            delta=(after[first]-before[first])&255
            run_end[k]=run_end[k+1] if k+1<n and dirty[k+1]==first+1 and ((after[first+1]-before[first+1])&255)==delta else k
            end=run_end[k];add_cost=4+dp[end+1]
            if add_cost<=literal_cost:
                dp[k]=add_cost;choices[k]=(True,end,dirty[end],delta)
            else:
                dp[k]=literal_cost;choices[k]=(False,best_literal[1],last,0)
        at=0
        while at<n:
            addition,end,last,delta=choices[at];first=dirty[at];count=last-first+1
            result+=struct.pack('<HB',(first*3+channel)|(0x600 if addition else 0x400),count)
            result+=bytes([delta]) if addition else after[first:last+1]
            at=end+1
    result+=b'\xff\xff\0'
    original=contiguous_patch(parent,target)
    return bytes(result) if len(result)<len(original) else original


def apply(parent,program):
    result=bytearray(parent);at=0
    while True:
        assert at+3<=len(program)
        token,count=struct.unpack_from('<HB',program,at);at+=3
        if token==65535:
            assert not count and at==len(program);return bytes(result)
        mode=token>>9;offset=token&511;stride=3 if mode&2 else 1
        assert mode<=3 and count and offset+(count-1)*stride<len(result)
        size=1 if mode&1 else count
        assert at+size<=len(program)
        for i in range(count):
            index=offset+i*stride
            result[index]=(result[index]+program[at])&255 if mode&1 else program[at+i]
        at+=size
