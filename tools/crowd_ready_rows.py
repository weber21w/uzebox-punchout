"""Place pretrimmed crowd rows in already unused fight/intro RAM.

This changes only metadata; pixel bytes stay in the original fight atlas.
The raw CW input size is remembered so incremental builds never append twice.
"""
import json,struct
from build_crowd_assets import descriptors

def place(match,pf,cw,original,entrance):
    old=struct.unpack_from('<I',cw,36)[0]
    if old:cw=cw[:old]
    else:old=len(cw)
    # The initializer is the final meaningful item in the base resource.
    # Its sector padding need not separate it from the ready-row pool.
    end=struct.unpack_from('<H',cw,32)[0]
    assert end
    while True:
        offset,n=struct.unpack_from('<HB',cw,end);end+=3
        if offset==65535:break
        end+=n
    assert not any(cw[end:old])
    cw=cw[:end];old=end
    struct.pack_into('<I',cw,36,old)
    cw[256:512]=bytes(256)
    from compact_bout_intros import crowd_tail_capacity
    from resident_round_return_assets import crowd_capacity
    capacity=min(crowd_tail_capacity(match),crowd_capacity(match))
    descriptor=struct.unpack_from('<I',original,32)[0]-32768
    height=original[12];poses=struct.unpack_from('<H',original,10)[0]
    pending=[];total=0;in_cw=0;in_pf=0;payloads=[]
    xmin,xmax=struct.unpack_from('<bb',original,16)
    for pose in range(poses):
        at,n=struct.unpack_from('<HH',original,320+pose*4)
        rows=descriptors(original[descriptor+at:descriptor+at+n],height)
        first,last=cw[64+pose*2:66+pose*2];data=bytearray()
        for lo,hi,flags in rows[first:last]:
            address=lo+hi*256+((flags>>7)<<16)
            raw=original[address-32768:address-32768+32]
            pixels=[v for b in raw for v in (b>>4,b&15)]
            used=[i for i,v in enumerate(pixels) if v]
            if not used:data+=bytes(4);continue
            start=min(used)&254;end=max(used)+1
            x=(flags&127)+24+start
            assert x+xmin>=0 and (flags&127)+24+end+xmax<=240
            address+=start//2;length=(end-start+1)//2
            assert 0<length<=32 and address<131072
            data+=struct.pack('<HBB',address&65535,x,length|((address>>16)<<7))
        assert len(data)==(last-first)*4
        total+=len(data)
        payloads.append((pose,bytes(data)))
    pf_start=len(pf)
    def overlap(pool,data):
        return next((n for n in range(min(len(pool),len(data)-1),0,-1) if pool[-n:]==data[:n]),0)
    # Largest arrays first expose reusable subarrays and overlapping row runs.
    # Only descriptors are shared; every source pixel and pose stays intact.
    for pose,data in sorted(payloads,key=lambda p:(-len(p[1]),p[1])):
        at=cw.find(data,old)
        if at>=0:pending.append((pose,at));continue
        at=pf.find(data,pf_start)
        if at>=0:
            address=32768+at
            struct.pack_into('<HB',cw,256+pose*3,address&65535,address>>16);continue
        shared=overlap(cw[old:],data)
        if len(cw)+len(data)-shared<=capacity:
            pending.append((pose,len(cw)-shared));cw+=data[shared:];in_cw+=len(data)-shared
        else:
            shared=overlap(pf[pf_start:],data);address=32768+len(pf)-shared
            assert len(pf)+len(data)-shared<=97792,(match,pose,'ready row capacity',len(pf),len(data),capacity)
            struct.pack_into('<HB',cw,256+pose*3,address&65535,address>>16)
            pf+=data[shared:];in_pf+=len(data)-shared
    cw+=bytes((-len(cw))%512);pf+=bytes((-len(pf))%512)
    assert len(cw)<=capacity and len(pf)<=98304
    for pose,offset in pending:
        struct.pack_into('<HB',cw,256+pose*3,(offset-len(cw))&65535,3)
    struct.pack_into('<I',cw,4,len(cw));struct.pack_into('<I',pf,4,len(pf))
    return pf,cw,dict(match=match,ready_row_bytes=total,in_crowd_tail=in_cw,in_fight_slack=in_pf,
        crowd_resource_bytes=len(cw),fight_resource_bytes=len(pf),extra_pixel_bytes=0)
