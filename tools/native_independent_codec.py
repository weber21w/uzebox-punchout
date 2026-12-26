"""Lossless NR54 row operands, with direct per-row offsets and no predictors."""
import struct
from native_row_predict import decode as predictive_decode

def encode_row(row):
    spi,draws=row['spi'],row['draws']
    flags=bool(spi)+2*bool(draws)+4*(len(draws)>1)+8*row['ko']+16*(bool(spi) and spi[3])
    assert len(draws)<=2 and (not row['ko'] or spi and draws)
    out=bytearray((flags|(32 if spi and spi[0]!=spi[1] else 0),))
    if spi:
        normal,tired,x,_=spi;assert 0<=normal<32768 and 0<=tired<32768 and 0<=x<256
        out+=struct.pack('<HB',normal,x)
        if normal!=tired:out+=struct.pack('<H',tired)
    for i,(pc,x) in enumerate(draws):
        assert 0<pc<(16384 if i==0 else 32768) and 0<=x<256
        out+=struct.pack('<HB',pc,x)
    return bytes(out)

def decode_row(raw):
    raw=bytes(raw)
    if not raw:raise ValueError('Empty independent record')
    flags=raw[0];at=1
    if flags&192 or flags&4 and not flags&2 or flags&8 and flags&3!=3 or flags&48 and not flags&1:raise ValueError('Independent flags')
    spi=None;draws=[]
    try:
        if flags&1:
            normal,x=struct.unpack_from('<HB',raw,at);at+=3;tired=normal
            if flags&32:tired=struct.unpack_from('<H',raw,at)[0];at+=2
            if normal>=32768 or tired>=32768:raise ValueError('Source ID width')
            spi=normal,tired,x,bool(flags&16)
        for i,bit in enumerate((2,4)):
            if flags&bit:
                pc,x=struct.unpack_from('<HB',raw,at);at+=3
                if not 0<pc<(16384 if i==0 else 32768):raise ValueError('Drawing PC')
                draws.append((pc,x))
    except struct.error as e:raise ValueError('Truncated independent record') from e
    if at!=len(raw):raise ValueError('Trailing independent bytes')
    return dict(ko=bool(flags&8),draws=draws,spi=spi)

def encode(rows):
    assert 1<=len(rows)<=8
    records=[encode_row(row) for row in rows];out=bytearray(len(rows));at=len(rows)
    for i,record in enumerate(records):out[i]=at;at+=len(record)
    out+=b''.join(records);assert len(out)==at<=104
    assert decode(out,len(rows))==rows
    return bytes(out)

def decode(raw,count):
    raw=bytes(raw)
    if not 1<=count<=8 or len(raw)<=count or raw[0]!=count:raise ValueError('Independent row table')
    offsets=list(raw[:count])+[len(raw)]
    if any(not count<=a<b<=len(raw) for a,b in zip(offsets,offsets[1:])):raise ValueError('Independent offsets')
    return [decode_row(raw[a:b]) for a,b in zip(offsets,offsets[1:])]

def rebuild(stream,source_rows):
    """Rebuild every root/vector/exception/dictionary address; returns NR54."""
    stream=bytes(stream);assert stream[:4]==b'NR52' and len(stream)==20+int.from_bytes(stream[8:10],'little')
    raw=stream[20:];classes=int.from_bytes(stream[6:8],'little');dictionary=int.from_bytes(stream[14:16],'little');keys=stream[18]
    assert dictionary==3*(classes+1)
    def word(at):
        assert 0<=at<=len(raw)-2
        return struct.unpack_from('<H',raw,at)[0]
    nodes={};references={};vectors=set();exceptions=set();payloads=[]
    for key in range(1,keys+1):
        at=word(dictionary+key*2);n=raw[at];assert n>=6 and (n-1)%5==0 and at+n<len(raw)
        nodes['dict',at]=bytearray(raw[at:at+n+1])
    for root in range(classes+1):
        at=word(root*2)
        if at&32768:vectors.add(at&32767)
        elif at and ('table',at) not in nodes:
            end=at+1;refs=[];assert raw[at]
            for _ in range(raw[at]):
                first=raw[end];end+=1
                if first==255:end+=2
                flags=raw[end];assert not flags&240;end+=1+bool(flags&1)+bool(flags&2)+bool(flags&4)
                vp=word(end);vectors.add(vp);refs.append((end-at,'vector',vp));end+=2
                if flags&8:
                    ep=word(end);exceptions.add(ep);refs.append((end-at,'exception',ep));end+=2
            nodes['table',at]=bytearray(raw[at:end]);references['table',at]=refs
    def payload(at,size,count):
        old=predictive_decode(raw[at:at+size],count)
        assert all(r['spi'] is None or max(r['spi'][:2])<source_rows for r in old)
        encoded=encode(old);payloads.append(dict(old_address=at,old_bytes=size,count=count,new_bytes=len(encoded),semantic_rows=old))
        return encoded
    for at in sorted(vectors-{0,32767}):
        tag=raw[at];size=tag&63;mode=tag>>6;cursor=at+1
        if size==63:size=raw[cursor];cursor+=1
        masks=bytes();valid=255
        if mode==2:masks=raw[cursor:cursor+1];cursor+=1
        elif mode==3:masks=raw[cursor:cursor+2];valid=masks[0];cursor+=2
        assert valid
        encoded=payload(cursor,size,valid.bit_count())
        header=bytes(((mode<<6)|min(len(encoded),63),))+(bytes((len(encoded),)) if len(encoded)>=63 else b'')
        nodes['vector',at]=bytearray(header+masks+encoded)
    for at in sorted(exceptions-{0}):
        assert raw[at];cursor=at+1;out=bytearray((raw[at],))
        for _ in range(raw[at]):
            key,origin,mask,size=raw[cursor:cursor+4];cursor+=4;assert mask and size
            encoded=payload(cursor,size,mask.bit_count());out+=bytes((key,origin,mask,len(encoded)))+encoded;cursor+=size
        nodes['exception',at]=out
    prefix=dictionary+2*(keys+1);new=bytearray(raw[:prefix]);mapping={}
    for kind in ('dict','table','vector','exception'):
        for key in sorted(k for k in nodes if k[0]==kind):
            mapping[key]=len(new);new+=nodes[key]
    assert len(new)<32767
    def target(kind,at):return at if not at or kind=='vector' and at==32767 else mapping[kind,at]
    for root in range(classes+1):
        p=word(root*2);value=(32768|target('vector',p&32767)) if p&32768 else target('table',p)
        struct.pack_into('<H',new,root*2,value)
    struct.pack_into('<H',new,dictionary,0)
    for key in range(1,keys+1):struct.pack_into('<H',new,dictionary+key*2,mapping['dict',word(dictionary+key*2)])
    for key,refs in references.items():
        for offset,kind,old in refs:struct.pack_into('<H',new,mapping[key]+offset,target(kind,old))
    header=bytearray(stream[:20]);header[:4]=b'NR54';struct.pack_into('<H',header,8,len(new))
    result=bytes(header+new)
    # Inspect reconstructed graph using its own addresses and compare every
    # dictionary, table edge, decoded vector and exception with the old graph.
    for root in range(classes+1):
        p=word(root*2);q=struct.unpack_from('<H',new,root*2)[0]
        assert q==((32768|target('vector',p&32767)) if p&32768 else target('table',p))
    for key in range(1,keys+1):
        old=word(dictionary+key*2);at=struct.unpack_from('<H',new,dictionary+key*2)[0]
        assert bytes(new[at:at+1+new[at]])==bytes(nodes['dict',old])
    for at in vectors-{0,32767}:
        old_at=at;tag=raw[at];size=tag&63;mode=tag>>6;p=at+1
        if size==63:size=raw[p];p+=1
        mask=255
        if mode==2:p+=1
        elif mode==3:mask=raw[p];p+=2
        q=mapping['vector',old_at];t=new[q];n=t&63;q+=1
        if n==63:n=new[q];q+=1
        if mode==2:q+=1
        elif mode==3:q+=2
        assert decode(new[q:q+n],mask.bit_count())==predictive_decode(raw[p:p+size],mask.bit_count())
    for at in exceptions-{0}:
        p=at+1;q=mapping['exception',at]+1;assert raw[at]==new[q-1]
        for _ in range(raw[at]):
            key,origin,mask,size=raw[p:p+4];p+=4;k,o,m,n=new[q:q+4];q+=4
            assert (key,origin,mask)==(k,o,m) and decode(new[q:q+n],mask.bit_count())==predictive_decode(raw[p:p+size],mask.bit_count())
            p+=size;q+=n
    return result,dict(classes=classes,keys=keys,vectors=len(vectors-{0,32767}),exception_tables=len(exceptions-{0}),payloads=len(payloads),decoded_rows=sum(p['count'] for p in payloads),old_bytes=len(stream),new_bytes=len(result),all_graph_edges_rebound=True,all_program_semantics_exact=True)
