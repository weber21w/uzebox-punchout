"""Variable cropped rows that preserve both resident fight crowd buffers.

Only hidden packets are overwritten. The active map and every packet it
references remain pinned until the original frame's commit field.
"""
import struct
from collections import Counter,defaultdict
from triplet_movie import Allocator,HEADER,HEADER_AT,replay
from triplet_movie_rows import Encoder,PAL
from triplet_movie_colors import normalize
from probe_128k_round_buffers import original_frames


def frame_packets(frames,window):
    for at in range(0,len(frames),window):
        chunk=frames[at:at+window];geometry=[]
        for y in range(192):
            margin=chunk[0][1][y*80]
            used=[x for x in range(80) if any(f[1][y*80+x]!=margin for f in chunk)]
            left=min(used) if used else 0;end=max(used)+1 if used else 1
            # The timed margin loop emits one hardware color for all three
            # pixels. A multicolor triplet must stay in the streamed body.
            if any(len({f[2][c*256+margin] for c in range(3)})!=1 for f in chunk):left,end=0,80
            geometry.append((left,end-left,margin))
        for _,pixels,_ in chunk:
            yield [bytes((left,n,margin))+pixels[y*80+left:y*80+left+n]
                for y,(left,n,margin) in enumerate(geometry)]


def build(image,meta,movie,match,round_no,window=1,preseed=False,fifo_bytes=4096,decoded_frames=None,priority_fields=(),staged_palette=False,expire_seeds=False,seed_slack=1536,single_map=False):
    frames,handoff=original_frames(movie) if decoded_frames is None else decoded_frames
    if staged_palette:
        from triplet_palette_assign import normalize as assign_palette
        frames,colors=assign_palette(frames)
    else:frames,colors=normalize(frames)
    assert fifo_bytes>=512 and fifo_bytes&(fifo_bytes-1)==0
    # Give the allocator ordinary immutable names for both crowd surfaces.
    meta=dict(meta,regions=[dict(r,name='preserved_'+r['name']) if r['name'] in
        ('crowd_front','crowd_back','pose_command_cache') else r for r in meta['regions']])
    alloc=Allocator(image,meta);alloc.place('header',bytes(HEADER.size),at=HEADER_AT)
    assert not (single_map and staged_palette)
    map_bytes=384 if single_map else 768
    fifo=alloc.place('fifo',bytes(fifo_bytes));maps=alloc.place('row_maps',bytes(map_bytes))
    start=struct.unpack_from('<H',movie,256)[0];audio_at=struct.unpack_from('<H',movie,8)[0]
    audio=movie[audio_at:start]
    # Bridged entrance music stays active for ~8-10 fight frames after handoff before
    # relocating to 24576. Never place it in Bank-1 live fight write buffers (122880..130688,
    # especially scanline_commands_back 129152..130176) or Bank-0 crowd_cache (33280..41472).
    audio_forbid=((122880,130688),(33280,41472),(65536,72704))
    audio_address=alloc.place('audio',audio+bytes(17),forbid=audio_forbid)
    assert not any(audio_address<f_hi and audio_address+len(audio)+17>f_lo for f_lo,f_hi in audio_forbid)
    palette_stage=alloc.place('pending_palette',frames[0][2]) if staged_palette else None
    rows=list(frame_packets(frames,window))
    last_use={key:i for i,frame in enumerate(rows) for key in frame}
    pool=list(alloc.free);initial_rows=rows[0];resident={};locations={};seeds=set();seed_bytes=0
    if preseed:
        size=lambda keys:sum((len(k)+1)&~1 for k in keys)
        unions=[set(a)|set(b) for a,b in zip(rows,rows[1:])]
        requirements=[size(keys) for keys in unions]
        assert seed_slack>=0
        limit=sum(hi-lo for lo,hi in pool)-seed_slack
        priority=Counter()
        for i in range(1,len(frames)):
            if frames[i][0]-frames[i-1][0]<=2:
                priority.update(set(rows[i])-set(rows[i-1]))
            if frames[i][0] in priority_fields:
                priority.update({key:100000 for key in set(rows[i])-set(rows[i-1])})
        chosen=[]
        for key in sorted(priority,key=lambda k:(-priority[k],-len(k),k)):
            n=(len(key)+1)&~1
            trial=[need+(0 if key in keys or expire_seeds and i>last_use[key] else n)
                for i,(need,keys) in enumerate(zip(requirements,unions))]
            if max(trial)<=limit:
                chosen.append(key);requirements=trial;seed_bytes+=n
        for key in sorted(chosen,key=lambda k:(-len(k),k)):
            at=alloc.place('movie_row_seed',key);resident[at]=key;locations[key]=at;seeds.add(at)
    for key in sorted(set(initial_rows),key=lambda v:(-len(v),v)):
        if key in locations:continue
        at=alloc.place('initial_row',key);resident[at]=key;locations[key]=at
    table=b''.join(struct.pack('<H',locations[key]>>1) for key in initial_rows)
    alloc.image[maps:maps+map_bytes]=table*(1 if single_map else 2)
    expirations={at:last_use[resident[at]] for at in seeds};seed_count=len(seeds)
    enc=Encoder(alloc.image,{at:len(key) for at,key in resident.items()});enc.palette=bytearray(frames[0][2])
    initial=bytes(alloc.image);front=0;reused=new=peak=0
    for frame_index,((due,pixels,palette),wanted) in enumerate(zip(frames[1:],rows[1:]),1):
        # Seed storage is ordinary movie scratch after its final use. Active
        # front pointers remain pinned separately until their next commit.
        if expire_seeds:seeds={at for at in seeds if expirations[at]>=frame_index}
        enc.stream+=struct.pack('<H',due)
        active=set(at<<1 for at in struct.unpack_from('<192H',enc.work,maps+front*384))
        known=defaultdict(list)
        for at,key in resident.items():known[key].append(at)
        selected={key:min(known[key],key=lambda at:(at not in active,at)) for key in set(wanted) if key in known}
        reused+=len(selected);pinned=active|set(selected.values())|seeds
        free=list(pool)
        for at in sorted(pinned):
            size=len(resident[at]);remaining=[]
            for lo,hi in free:
                if at>=hi or at+size<=lo:remaining.append((lo,hi));continue
                assert lo<=at and at+size<=hi
                if lo<at:remaining.append((lo,at))
                if at+size<hi:remaining.append((at+size,hi))
            free=remaining
        enc.slots={at:len(key) for at,key in resident.items()};enc.index()
        for key in sorted(set(wanted)-set(selected),key=lambda v:(-len(v),v)):
            choices=[(hi-lo,(lo+1)&~1,i) for i,(lo,hi) in enumerate(free) if ((lo+1)&~1)+len(key)<=hi]
            for at,data in resident.items():
                if len(data)!=len(key) or data[:3]!=key[:3]:continue
                choices.extend((hi-lo,at,i) for i,(lo,hi) in enumerate(free) if lo<=at and at+len(key)<=hi)
            assert choices,('dynamic row pool exhausted',match,round_no,due,len(key),sum(hi-lo for lo,hi in free))
            # Reuse an old hidden packet's unchanged pixels where possible.
            # Equal candidates use best fit to retain the largest gaps.
            _,at,i=min(choices,key=lambda v:(sum(a!=b for a,b in zip(enc.work[v[1]:v[1]+len(key)],key)),v))
            lo,hi=free.pop(i)
            if lo<at:free.append((lo,at))
            if at+len(key)<hi:free.append((at+len(key),hi))
            resident={base:data for base,data in resident.items() if base+len(data)<=at or base>=at+len(key)}
            resident[at]=key;selected[key]=at;pinned.add(at);new+=1
            enc.patch(at,key[:3]);enc.patch(at+3,key[3:],copy=True)
        peak=max(peak,sum(len(resident[at])+(len(resident[at])&1) for at in pinned))
        hidden=0 if single_map else front^1;table=b''.join(struct.pack('<H',selected[key]>>1) for key in wanted)
        enc.patch(maps+hidden*384,table);enc.patch(PAL,palette,max_size=254)
        enc.stream.append(0);front=hidden
    enc.stream+=struct.pack('<HB',handoff,255);stream=bytes(enc.stream)
    initial=bytearray(initial)
    header=bytearray(HEADER.pack(b'TMI8' if single_map else b'TMI7' if staged_palette else b'TMI6',192,len(audio),maps,audio_address,fifo,fifo_bytes,len(stream),handoff,movie[272:277],match,round_no))
    if staged_palette:header[35:38]=palette_stage.to_bytes(3,'little')
    initial[HEADER_AT:HEADER_AT+len(header)]=header;initial[fifo:fifo+fifo_bytes]=stream[:fifo_bytes]
    assert all(a==b or not keep for a,b,keep in zip(image,initial,alloc.live))
    checks=replay(initial,stream,[None]*192,frames,handoff,alloc.live,maps,palette_stage,single_map)
    prefix=bytearray(1024);prefix[:len(header)]=header;prefix[256:1024]=frames[0][2]
    payload=bytes(prefix)+initial+stream;payload+=bytes(-len(payload)%512)
    return payload,dict(passed=True,storage_and_host_replay_only=True,runtime_verified=False,
        field_469_handoff_verified=False,match=match,round=round_no,handoff_field=handoff,
        capacity=131072,initial_memory_offset=1024,stream_offset=132096,stream_bytes=len(stream),
        fifo_bytes=fifo_bytes,header_address=HEADER_AT,row_maps_address=maps,audio_address=audio_address,
        audio_bytes=len(audio),available_bytes=alloc.available,row_pool_bytes=sum(hi-lo for lo,hi in pool),
        peak_pinned_row_bytes=peak,free_bytes=sum(hi-lo for lo,hi in pool)-peak,
        active_row_map_sram_bytes=384,single_row_map=single_map,spi_row_map_bytes=map_bytes,first_fight_command_front_preserved=True,
        live_fight_assets_preserved=True,fight_crowd_buffers_preserved=True,fight_pose_cache_preserved=True,mac_relocation_required=True,
        copy_records=enc.copies,copy_bytes=enc.copy_bytes,rows_reused=reused,new_row_packets=new,
        variable_row_geometry=True,row_geometry_window=window,preseeded_packets=seed_count,
        expiring_seeds=expire_seeds,
        seed_slack=seed_slack,
        preseeded_bytes=seed_bytes,seed_priority_fields=list(priority_fields),palette_stage_address=palette_stage,**checks,**colors)
