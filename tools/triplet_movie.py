"""Lossless scattered entrance buffers sharing dead/mutable fight storage.

TMI3 is an intermediate resource for the eventual single-UZE loader. Native
rows use aligned two-byte SPI word pointers, so a 192-entry active row map
fits in 384 SRAM bytes while addressing either 64-KiB bank.
"""
import struct
from collections import defaultdict
import numpy as np
from probe_128k_round_buffers import original_frames,crop_frames
from round_return_stream import commands
from triplet_reclaim import dead_ranges

HEADER=struct.Struct('<4sHHIIIHIH5sBB3x')
HEADER_AT=11764
PALETTE_FLAG=0x800000
BORROWABLE={'crowd_cache','crowd_front','crowd_back','scanline_commands_back','pose_command_cache'}


class Allocator:
    def __init__(self,image,meta):
        self.image=bytearray(image);self.live=bytearray(131072);self.allocations=[]
        for region in meta['regions']:
            if region['name'] not in BORROWABLE:
                at,n=region['address'],region['bytes'];self.live[at:at+n]=bytes([1])*n
        for region in dead_ranges(image):
            at,n=region['address'],region['bytes'];self.live[at:at+n]=bytes(n)
        self.free=[];at=0
        while at<131072:
            if self.live[at]:at+=1;continue
            end=at+1
            while end<131072 and not self.live[end] and end//65536==at//65536:end+=1
            self.free.append((at,end));at=end
        self.available=sum(end-at for at,end in self.free)

    def place(self,name,data,at=None,forbid=()):
        n=len(data)
        options=[]
        for i,(lo,hi) in enumerate(self.free):
            segs=[(lo,hi)]
            for f_lo,f_hi in forbid:
                nxt=[]
                for s_lo,s_hi in segs:
                    if s_hi<=f_lo or s_lo>=f_hi:nxt.append((s_lo,s_hi))
                    else:
                        if s_lo<f_lo:nxt.append((s_lo,f_lo))
                        if s_hi>f_hi:nxt.append((f_hi,s_hi))
                segs=nxt
            for s_lo,s_hi in segs:
                start=(s_lo+1)&~1 if at is None else at
                if s_lo<=start and start+n<=s_hi:options.append((s_hi-s_lo,start,i))
        assert options,(name,n,self.free,forbid)
        _,start,i=min(options);lo,hi=self.free.pop(i)
        if lo<start:self.free.append((lo,start))
        if start+n<hi:self.free.append((start+n,hi))
        self.image[start:start+n]=data
        self.allocations.append(dict(name=name,address=start,bytes=n))
        return start


def render(image,rows,front,maps=None,map_snapshot=None):
    output=bytearray()
    for y,row in enumerate(rows):
        at=(struct.unpack_from('<H',map_snapshot,y*2)[0]<<1 if map_snapshot is not None else
            row['addresses'][front] if maps is None else struct.unpack_from('<H',image,maps+front*384+y*2)[0]<<1)
        left,count,margin=image[at:at+3]
        if row is not None:assert (left,count,margin)==(row['left'],row['count'],row['margin'])
        output+=bytes([margin])*left+image[at+3:at+3+count]+bytes([margin])*(80-left-count)
    return bytes(output)


def replay(initial,stream,rows,frames,handoff,live,maps=None,palette_stage=None,single_map=False):
    image=bytearray(initial);palette=bytearray(frames[0][2]);front=0;at=0;frame=0;writes=0
    snapshot=bytes(image[maps:maps+384]) if single_map else None
    assert render(image,rows,front,maps)==frames[0][1]
    while True:
        due=struct.unpack_from('<H',stream,at)[0];at+=2
        while True:
            n=stream[at];at+=1
            if n in (0,255):break
            if n==128:
                n=stream[at];address=PALETTE_FLAG|struct.unpack_from('<H',stream,at+1)[0];at+=3
                data=stream[at:at+n];at+=n
            elif n&127==82:
                address=struct.unpack_from('<H',stream,at)[0]|((n>>7)<<16)
                tag=stream[at+2];source=struct.unpack_from('<H',stream,at+3)[0]|((tag>>7)<<16)
                at+=5;n=tag&127;data=bytes(image[source:source+n])
            else:
                address=struct.unpack_from('<H',stream,at)[0]|((n>>7)<<16);at+=2;n&=127
                data=stream[at:at+n];at+=n
            assert len(data)==n
            if address&PALETTE_FLAG:
                address&=~PALETTE_FLAG;assert address+n<=768
                if palette_stage is not None:image[palette_stage+address:palette_stage+address+n]=data
                else:
                    visible=set(render(image,rows,front,maps,snapshot))
                    assert all((address+i)%256 not in visible or palette[address+i]==v for i,v in enumerate(data))
                    palette[address:address+n]=data
            else:
                assert address+n<=131072 and not any(live[address:address+n])
                if single_map:
                    # The raster retains its committed table in SRAM. Only
                    # that table's SPI row packets must survive preparation.
                    for row in struct.unpack('<192H',snapshot):
                        row<<=1;end=row+3+image[row+1]
                        assert address+n<=row or address>=end,('active row overwritten',frame,address,n,row,end)
                image[address:address+n]=data;writes+=n
        if n==255:
            assert due==handoff and at==len(stream) and frame==len(frames)-1
            assert all(a==b or not keep for a,b,keep in zip(initial,image,live))
            return dict(commits=frame,pixel_indices_checked=len(frames)*15360,
                palette_bytes_checked=len(frames)*768,patch_bytes_written=writes)
        if single_map:
            assert render(image,rows,front,maps,snapshot)==frames[frame][1],('active pixels',frame,due)
            snapshot=bytes(image[maps:maps+384])
        else:front^=1
        frame+=1
        if palette_stage is not None:palette[:]=image[palette_stage:palette_stage+768]
        assert frame<len(frames) and due==frames[frame][0]
        assert render(image,rows,front,maps)==frames[frame][1],('pixels',frame,due)
        assert palette==frames[frame][2],('palette',frame,due)


def build(image,meta,movie,match,round_no,fifo_bytes=4096,row_reuse=False,stable_colors=False):
    frames,handoff=original_frames(movie);color_checks={}
    if stable_colors:
        from triplet_movie_colors import normalize
        frames,color_checks=normalize(frames)
    cropped,_=crop_frames(frames)
    pixels=np.frombuffer(b''.join(v[1] for v in frames),dtype=np.uint8).reshape(len(frames),192,80)
    fixed=[bool(np.all(pixels[:,y]==pixels[0,y])) for y in range(192)]
    alloc=Allocator(image,meta);alloc.place('header',bytes(HEADER.size),at=HEADER_AT)
    fifo=alloc.place('fifo',bytes(fifo_bytes));maps=alloc.place('row_maps',bytes(768))
    start=struct.unpack_from('<H',movie,256)[0];audio_at=struct.unpack_from('<H',movie,8)[0]
    audio=movie[audio_at:start];audio_address=alloc.place('audio',audio+bytes(17))
    rows=[]
    # Largest packets first reduces unusable fragments without changing the
    # native row order. Every packet stays within a physical 64-KiB bank.
    tasks=[]
    for y,(_,_,left,count,margin) in enumerate(cropped):
        rows.append(dict(left=left,count=count,margin=margin,addresses=[None,None],invariant=fixed[y]))
        packet=bytes((left,count,margin))+frames[0][1][y*80+left:y*80+left+count]
        for layer in range(1 if fixed[y] else 2):tasks.append((y,layer,packet))
    for y,layer,packet in sorted(tasks,key=lambda v:-len(v[2])):
        rows[y]['addresses'][layer]=alloc.place(f'row_{y}_{layer}',packet)
        if fixed[y]:rows[y]['addresses'][1]=rows[y]['addresses'][0]
    for layer in range(2):
        table=b''.join(struct.pack('<H',row['addresses'][layer]>>1) for row in rows)
        alloc.image[maps+layer*384:maps+(layer+1)*384]=table
    stream=bytearray();new_group=True;work=bytearray(alloc.image);dictionary={};copy_records=copy_bytes=0
    def index_rows():
        result=defaultdict(list)
        for row in rows:
            for base in set(row['addresses']):
                begin=base+3;end=begin+row['count']
                for at in range(begin,end-7):
                    key=bytes(work[at:at+8])
                    if len(result[key])<32:result[key].append((at,end))
        return result
    def emit_literal(target,data):
        if not data:return
        stream.append(len(data)|((target>>16)<<7));stream.extend(struct.pack('<H',target&65535));stream.extend(data)
        work[target:target+len(data)]=data
    def emit_pixels(target,data):
        nonlocal copy_records,copy_bytes
        if work[target:target+len(data)]==data:return
        cursor=literal=0
        while cursor<len(data):
            best=(0,0)
            if len(data)-cursor>=8:
                for source,end in dictionary.get(data[cursor:cursor+8],[]):
                    if work[source:source+8]!=data[cursor:cursor+8]:continue
                    n=8;limit=min(end-source,len(data)-cursor)
                    while n<limit and work[source+n]==data[cursor+n]:n+=1
                    if source<target+cursor and source+n>target+literal:continue
                    if n>best[0]:best=(n,source)
                    if n==len(data)-cursor:break
            n,source=best
            if n>=12 or (n>=8 and cursor==literal and n==len(data)-cursor):
                emit_literal(target+literal,data[literal:cursor]);destination=target+cursor
                stream.append(82|((destination>>16)<<7));stream.extend(struct.pack('<H',destination&65535))
                stream.append(n|((source>>16)<<7));stream.extend(struct.pack('<H',source&65535))
                work[destination:destination+n]=bytes(work[source:source+n])
                copy_records+=1;copy_bytes+=n;cursor+=n;literal=cursor
            else:cursor+=1
        emit_literal(target+literal,data[literal:])
    for due,address,data in (() if row_reuse else commands(movie)):
        if new_group:stream+=struct.pack('<H',due);new_group=False;dictionary=index_rows()
        if address in (65531,65534):
            stream.append(0 if address==65531 else 255);new_group=True;continue
        if address&32768:
            targets=[(PALETTE_FLAG|(address&32767),data)]
        else:
            layer,offset=divmod(address,16384);assert layer<2
            targets=[];cursor=0
            while cursor<len(data):
                y,x=divmod(offset,80);n=min(80-x,len(data)-cursor);row=rows[y]
                first=min(n,max(0,row['left']-x));end=min(n,max(0,row['left']+row['count']-x))
                part=data[cursor:cursor+n]
                assert part[:first]==bytes([row['margin']])*first
                assert part[end:]==bytes([row['margin']])*(n-end)
                if first<end and not row['invariant']:
                    target=row['addresses'][layer]+3+x+first-row['left'];targets.append((target,part[first:end]))
                cursor+=n;offset+=n
        for target,data in targets:
            assert 0<len(data)<255
            if target&PALETTE_FLAG:
                stream+=bytes((128,len(data)))+struct.pack('<H',target&~PALETTE_FLAG)
                stream+=data
            else:
                assert len(data)<=80
                emit_pixels(target,data)
    extra={}
    if row_reuse:
        from triplet_movie_rows import encode
        stream,extra=encode(alloc.image,rows,maps,frames,handoff)
        copy_records,copy_bytes=extra.pop('copy_records'),extra.pop('copy_bytes')
    magic=b'TMI5' if stable_colors else b'TMI4' if row_reuse else b'TMI3'
    header=HEADER.pack(magic,192,len(audio),maps,audio_address,fifo,fifo_bytes,len(stream),handoff,movie[272:277],match,round_no)
    alloc.image[HEADER_AT:HEADER_AT+len(header)]=header
    alloc.image[fifo:fifo+min(fifo_bytes,len(stream))]=stream[:fifo_bytes]
    initial=bytes(alloc.image)
    assert all(a==b or not keep for a,b,keep in zip(image,initial,alloc.live))
    checks=replay(initial,stream,rows,frames,handoff,alloc.live,maps)
    prefix=bytearray(1024);prefix[:len(header)]=header;prefix[256:1024]=frames[0][2]
    payload=bytes(prefix)+initial+stream;payload+=bytes(-len(payload)%512)
    return payload,dict(passed=True,storage_and_host_replay_only=True,runtime_verified=False,
        field_469_handoff_verified=False,match=match,round=round_no,handoff_field=handoff,
        capacity=131072,initial_memory_offset=1024,stream_offset=132096,stream_bytes=len(stream),
        fifo_bytes=fifo_bytes,header_address=HEADER_AT,row_maps_address=maps,audio_address=audio_address,
        copy_records=copy_records,copy_bytes=copy_bytes,
        audio_bytes=len(audio),available_bytes=alloc.available,allocated_bytes=sum(v['bytes'] for v in alloc.allocations),
        free_bytes=sum(hi-lo for lo,hi in alloc.free),initial_palette_bytes=768,active_row_map_sram_bytes=384,
        invariant_rows=sum(fixed),first_fight_command_front_preserved=True,live_fight_assets_preserved=True,
        mac_relocation_required=True,allocations=alloc.allocations,rows=rows,**checks,**extra,**color_checks)
