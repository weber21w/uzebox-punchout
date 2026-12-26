"""Copy-on-write movie rows: reuse resident packets and update word maps."""
import struct
from collections import defaultdict

PAL=0x800000


class Encoder:
    def __init__(self,image,slots):
        self.work=bytearray(image);self.stream=bytearray();self.slots=slots
        self.copies=self.copy_bytes=0

    def index(self):
        self.dictionary=defaultdict(list)
        for base,capacity in self.slots.items():
            begin=base+3;end=base+capacity
            for at in range(begin,end-7):
                key=bytes(self.work[at:at+8])
                if len(self.dictionary[key])<32:self.dictionary[key].append((at,end))

    def literal(self,target,data):
        if not data:return
        assert 0<len(data)<=80
        self.stream.append(len(data)|((target>>16)<<7));self.stream.extend(struct.pack('<H',target&65535));self.stream.extend(data)
        self.work[target:target+len(data)]=data

    def pixels(self,target,data):
        if self.work[target:target+len(data)]==data:return
        cursor=literal=0
        while cursor<len(data):
            best=(0,0)
            if len(data)-cursor>=8:
                for source,end in self.dictionary.get(data[cursor:cursor+8],[]):
                    if self.work[source:source+8]!=data[cursor:cursor+8]:continue
                    n=8;limit=min(end-source,len(data)-cursor)
                    while n<limit and self.work[source+n]==data[cursor+n]:n+=1
                    if source<target+cursor and source+n>target+literal:continue
                    if n>best[0]:best=(n,source)
                    if n==len(data)-cursor:break
            n,source=best
            if n>=12 or (n>=8 and cursor==literal and n==len(data)-cursor):
                self.literal(target+literal,data[literal:cursor]);destination=target+cursor
                self.stream.append(82|((destination>>16)<<7));self.stream.extend(struct.pack('<H',destination&65535))
                self.stream.append(n|((source>>16)<<7));self.stream.extend(struct.pack('<H',source&65535))
                self.work[destination:destination+n]=bytes(self.work[source:source+n])
                self.copies+=1;self.copy_bytes+=n;cursor+=n;literal=cursor
            else:cursor+=1
        self.literal(target+literal,data[literal:])

    def patch(self,target,data,max_size=80,copy=False):
        old=self.work[target:target+len(data)] if not target&PAL else self.palette[target&~PAL:(target&~PAL)+len(data)]
        changed=[i for i,(a,b) in enumerate(zip(old,data)) if a!=b]
        if not changed:return
        begin=end=changed[0]
        spans=[]
        for i in changed[1:]:
            if i-end<=4 and i-begin<max_size:end=i
            else:spans.append((begin,end+1));begin=end=i
        spans.append((begin,end+1))
        for begin,end in spans:
            chunk=data[begin:end]
            if target&PAL:
                self.stream+=bytes((128,len(chunk)))+struct.pack('<H',(target&~PAL)+begin)+chunk
                self.palette[(target&~PAL)+begin:(target&~PAL)+end]=chunk
            elif copy:self.pixels(target+begin,chunk)
            else:self.literal(target+begin,chunk)


def encode(image,rows,maps,frames,handoff):
    slots={at:row['count']+3 for row in rows for at in row['addresses']}
    enc=Encoder(image,slots);enc.palette=bytearray(frames[0][2]);front=0;reused=0;new=0
    for due,pixels,palette in frames[1:]:
        enc.stream+=struct.pack('<H',due)
        active=set(v<<1 for v in struct.unpack_from('<192H',enc.work,maps+front*384))
        wanted=[]
        for y,row in enumerate(rows):
            left,n,margin=row['left'],row['count'],row['margin']
            wanted.append(bytes((left,n,margin))+pixels[y*80+left:y*80+left+n])
        resident=defaultdict(list)
        for at,capacity in slots.items():resident[bytes(enc.work[at:at+capacity])].append(at)
        selected={};missing={}
        for key in wanted:
            if key in selected or key in missing:continue
            if resident[key]:
                selected[key]=min(resident[key],key=lambda at:(at not in active,at));reused+=1
            else:missing[key]=None
        pinned=active|set(selected.values());enc.index()
        for key in sorted(missing,key=lambda k:-len(k)):
            options=[at for at,size in slots.items() if at not in pinned and size==len(key)]
            assert options,('row pool exhausted',due,len(key),len(active),len(pinned))
            at=max(options,key=lambda a:sum(v==w for v,w in zip(enc.work[a:a+len(key)],key)))
            pinned.add(at);selected[key]=at;new+=1
            enc.patch(at,key[:3]);enc.patch(at+3,key[3:],copy=True)
        hidden=front^1;table=b''.join(struct.pack('<H',selected[key]>>1) for key in wanted)
        enc.patch(maps+hidden*384,table)
        enc.patch(PAL,palette,max_size=254)
        enc.stream.append(0);front=hidden
    enc.stream+=struct.pack('<HB',handoff,255)
    return bytes(enc.stream),dict(copy_records=enc.copies,copy_bytes=enc.copy_bytes,
        rows_reused=reused,new_row_packets=new,copy_on_write_rows=True)
