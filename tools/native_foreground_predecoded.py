"""FG64 candidate: exact keys with fixed 25-byte predecoded eight-row plans.

No runtime selects this format yet. Each result is a full16-bit record ID
and signed8-bit origin. Origins that cannot place a source for ANY legal
anchor are omitted; zero keeps fixed X88.
"""
import struct
from build_native_foreground_index import decode_vector,hash_key,lookup as old_lookup


def encode(plans,zero):
    result=bytearray(25)
    for fine,plan in enumerate(plans):
        if plan is None:continue
        rid,origin=plan;assert 0<=rid<65536
        if rid==zero:origin=0
        if origin>126:continue # anchor+8>=17, destination<=143
        assert -128<=origin<=126
        result[0]|=1<<fine
        struct.pack_into('<HB',result,1+fine*3,rid,origin&255)
    return bytes(result)


def select(raw,anchor,zero,fine):
    assert len(raw)==25 and 9<=anchor<240 and 0<=fine<8
    if not raw[0]>>fine&1:return None
    rid,origin=struct.unpack_from('<Hb',raw,1+fine*3)
    x=88 if rid==zero else anchor+8+origin
    return (rid,x) if 16<=x<=143 else None


def compile_index(old,zero):
    assert old[:4]==b'FG62' and old[22:24]==b'\x01\0' and 1<=old[5]<=16
    begin=struct.unpack_from('<H',old,14)[0]
    result=bytearray(old[:begin]);vectors={};entries=[]
    at=struct.unpack_from('<H',old,12)[0]
    while at<begin:
        nxt,vp,n=struct.unpack_from('<HHB',old,at)
        raw=old[vp+1:vp+1+old[vp]];plans=decode_vector(raw,old[5]);wire=encode(plans,zero)
        vectors.setdefault(wire,None);entries.append((at,wire));at+=5+n
    assert at==begin
    for wire in vectors:
        vectors[wire]=len(result);result+=wire
    for at,wire in entries:struct.pack_into('<H',result,at+2,vectors[wire])
    assert len(result)<65536
    result[:4]=b'FG64';result[22]=2
    struct.pack_into('<H',result,16,len(result))
    return bytes(result),dict(unique_vectors=len(vectors),vector_bytes=25*len(vectors),
        old_vector_bytes=len(old)-begin,bytes=len(result),delta=len(result)-len(old))


def lookup(raw,key):
    assert raw[:4]==b'FG64' and raw[22:24]==b'\x02\0'
    buckets=struct.unpack_from('<H',raw,8)[0]
    at=struct.unpack_from('<H',raw,24+2*(hash_key(key)&(buckets-1)))[0]
    remaining=struct.unpack_from('<H',raw,6)[0]
    while at:
        assert remaining;remaining-=1
        nxt,vp,n=struct.unpack_from('<HHB',raw,at)
        if n==len(key) and raw[at+5:at+5+n]==key:return raw[vp:vp+25]
        at=nxt
    return None
