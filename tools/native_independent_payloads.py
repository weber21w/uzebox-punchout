"""Enumerate all reachable NR52/NR54 payloads without resolving sampled keys."""
def payloads(stream):
    assert stream[:4] in (b'NR52',b'NR54');raw=stream[20:];classes=int.from_bytes(stream[6:8],'little');word=lambda at:int.from_bytes(raw[at:at+2],'little');vectors=set();exceptions=set();result=set()
    for root in range(classes+1):
        p=word(root*2)
        if p&32768:vectors.add(p&32767)
        elif p:
            at=p+1
            for _ in range(raw[p]):
                first=raw[at];at+=1+2*(first==255);flags=raw[at];at+=1+bool(flags&1)+bool(flags&2)+bool(flags&4);vectors.add(word(at));at+=2
                if flags&8:exceptions.add(word(at));at+=2
    for p in vectors-{0,32767}:
        tag=raw[p];size=tag&63;mode=tag>>6;at=p+1
        if size==63:size=raw[at];at+=1
        mask=255
        if mode==2:at+=1
        elif mode==3:mask=raw[at];at+=2
        result.add((at,size,mask.bit_count()))
    for p in exceptions-{0}:
        at=p+1
        for _ in range(raw[p]):
            _,_,mask,size=raw[at:at+4];at+=4;result.add((at,size,mask.bit_count()));at+=size
    return sorted(result)
