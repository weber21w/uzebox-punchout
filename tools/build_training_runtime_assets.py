"""Compact original training layers and perfect triplet lookup profiles."""
from pathlib import Path
import hashlib,json,struct
import numpy as np
from capture_training_layers import capture,scroll_pixels,WATER_TOP,WATER_END
from training_parallax import decode_loop
from build_crowd_assets import perfect_lookup

R=Path(__file__).resolve().parents[1]
TOP=48;HEIGHT=160;SPLIT=126-TOP


def build(raw,match):
    bg,frames=capture(match)
    poses=list(dict.fromkeys((rgb,mask) for _,rgb,mask in frames))
    sprite_colors={v for rgb,mask in poses for v,m in zip(rgb,mask) if m}
    near_colors=set(bg[126*240:])
    transparent=next(c for c in sorted(near_colors-sprite_colors))
    colors=[transparent]+sorted((near_colors|sprite_colors)-{transparent})
    assert len(colors)<=16
    ids={c:i for i,c in enumerate(colors)}
    background=np.array([ids.get(c,0) for c in bg],dtype=np.uint16).reshape(224,240)[TOP:TOP+HEIGHT]
    bg_rgb=np.frombuffer(bg,dtype=np.uint8).reshape(224,240)[TOP:TOP+HEIGHT]
    fixed=sorted({bytes(bg_rgb[y,x:x+3]) for y in range(HEIGHT) for x in range(0,240,3)})
    sprites=[]
    for rgb,mask in poses:
        sprites.append(np.array([ids[c] if m else 0 for c,m in zip(rgb,mask)],dtype=np.uint16).reshape(224,240)[TOP:TOP+HEIGHT])
    groups=[];job_map=bytearray(len(sprites)*80);key_sets=[];max_keys=0
    for sprite in sprites:
        for phase in range(80):
            rolled=np.concatenate((np.roll(background[:SPLIT],phase*3,axis=1),
                                   np.roll(background[SPLIT:],phase*6,axis=1)))
            image=np.where(sprite,sprite,rolled)[SPLIT:]
            keys={bytes(colors[int(v)] for v in row) for row in np.unique(image.reshape(-1,3),axis=0)}|set(fixed)
            max_keys=max(max_keys,len(keys));assert len(keys)<=256,len(keys)
            key_sets.append(keys)
    for index in sorted(range(len(key_sets)),key=lambda i:(-len(key_sets[i]),sorted(key_sets[i]))):
            keys=key_sets[index]
            fits=[i for i,g in enumerate(groups) if len(g|keys)<=256]
            group=min(fits,key=lambda i:len(keys-groups[i])) if fits else len(groups)
            if group==len(groups):groups.append(set())
            groups[group]|=keys;job_map[index]=group
    packed=lambda a:bytes(((a[:,0::2]<<4)|a[:,1::2]).astype(np.uint8).ravel())
    output=bytearray(1360)+packed(background[SPLIT:])
    bg_rows=len(output);output+=bytes(HEIGHT*2)
    bg_pool={}
    for y in range(HEIGHT):
        row=bytes(fixed.index(bytes(bg_rgb[y,x:x+3])) for x in range(0,240,3))
        if row not in bg_pool:bg_pool[row]=len(output);output+=row+row
        struct.pack_into('<H',output,bg_rows+y*2,bg_pool[row])
    output+=bytes((-len(output))%512)
    audio=len(output);old_audio=struct.unpack_from('<H',raw,8)[0]
    audio_end=decode_loop(raw)[2]
    output+=raw[old_audio:audio_end]
    timeline=bytes(poses.index((rgb,mask)) for _,rgb,mask in frames)
    row_tables=len(output);output+=bytes(len(poses)*(HEIGHT-SPLIT)*4)
    row_pool={}
    for pose,sprite in enumerate(sprites):
        for y in range(SPLIT,HEIGHT):
            occupied=np.flatnonzero(sprite[y]);address=left=count=0
            if len(occupied):
                left=int(occupied[0])//3;count=int(occupied[-1])//3+1-left
                pixels=sprite[y,left*3:(left+count)*3]
                if len(pixels)&1:pixels=np.append(pixels,0)
                row=bytes(((pixels[0::2]<<4)|pixels[1::2]).astype(np.uint8))
                if row not in row_pool:row_pool[row]=len(output);output+=row
                address=row_pool[row]
            struct.pack_into('<HBB',output,row_tables+(pose*(HEIGHT-SPLIT)+y-SPLIT)*4,address,left,count)
    profiles=len(output)
    palettes=[]
    for keys in groups:
        order=fixed+sorted(keys-set(fixed))
        codes={triple:i for i,triple in enumerate(order)}
        entries={(ids[t[0]]<<8)|(ids[t[1]]<<4)|ids[t[2]]:code for t,code in codes.items() if all(c in ids for c in t)}
        # CrowdEncode adds 64; bias its existing lookup result to obtain a
        # full 0..255 scene index without another AVR encoder implementation.
        output+=perfect_lookup({key:(code-64)&255 for key,code in entries.items()})
        palette=bytearray(768)
        for triple,code in codes.items():
            for channel,color in enumerate(triple):palette[channel*256+code]=color
        output+=palette;palettes.append(palette)
    jobs=len(output)
    for tick in range(484):
        pose=timeline[tick//4];phase=tick//6%80
        output+=struct.pack('<HHBB',row_tables+pose*(HEIGHT-SPLIT)*4,
            profiles+job_map[pose*80+phase]*1088,(-phase)%80,(-phase*2)%80)
    output+=bytes((-len(output))%512)
    assert len(output)<=65536,len(output)
    output[:4]=b'PSC2';struct.pack_into('<I',output,4,len(output))
    struct.pack_into('<HBB',output,8,audio,5,26)
    struct.pack_into('<2H',output,272,bg_rows,jobs)
    output[284:288]=b'TRL1';output[512:1280]=palettes[job_map[0]]
    report=dict(match=match,asset_bytes=len(output),poses=len(poses),profiles=len(groups),
        maximum_frame_triplets=max_keys,unique_sprite_rows=len(row_pool),
        rendered_movie_frames=0,display_height=HEIGHT,cropped_sky_rows=TOP,
        front_buffer=65536,back_buffer=65536+HEIGHT*80,
        spi_highest_address_exclusive=65536+2*HEIGHT*80,
        fits_128k=True,colors=len(colors),sprite_transparency_exact=True)
    return output,report


def finalize(raw,symbols):
    """Link the existing scene copy commands to the shared VM workspace."""
    bgrows,jobs=struct.unpack_from('<HH',raw,272)
    initial_lookup=struct.unpack_from('<H',raw,jobs+2)[0]
    output=bytearray(raw[:jobs]);locations={}
    def data(value):
        value=bytes(value)
        if value not in locations:locations[value]=len(output);output.extend(value)
        return locations[value]
    # Far and near constant runs share this pool. Searching for subranges
    # avoids storing a separate 69-byte near run alongside each 78-byte run.
    runs=data(b''.join(bytes((offset,))*78 for offset in range(80)))
    palette=symbols['po_palette']&65535
    def ram(name):return 0x8000+((symbols[name]&65535)-palette)
    shifts_at=((symbols['core']&65535)+512+53+255)&~255
    if shifts_at+HEIGHT>(symbols['core']&65535)+816:
        assert 'training_shift_full_pointer' in symbols,'Unaligned training table needs the full-pointer compositor'
        shifts_at=(symbols['core']&65535)+512+53
    assert shifts_at+HEIGHT<=(symbols['core']&65535)+816,('training workspace overflow',shifts_at)
    shifts_dst=0x8000+shifts_at-palette
    events=[];previous_lookup=initial_lookup;histories=[None,None];skipped_rows=0
    # Match the sustainable 10 Hz display cadence. Every original individual
    # Doc/Mac pose remains represented; interleaved duplicate jobs are omitted.
    times=list(range(0,480,6))
    assert len(times)%2==0
    for index,tick in enumerate(times):
        at=jobs+(tick if tick<484 else 0)*6
        sprite,lookup,far,near=struct.unpack_from('<HHBB',raw,at)
        back=(index&1)*HEIGHT*80;state=bytearray(32)
        shifts=bytes((-scroll_pixels(y,tick//6)//3)%80 for y in range(TOP,TOP+HEIGHT))
        struct.pack_into('<H',state,0,shifts_at)
        struct.pack_into('<HHH',state,6,bgrows,sprite,lookup)
        state[12:14]=bytes((far,near));struct.pack_into('<HH',state,14,1360,back)
        image=encoded_job(raw,bgrows,sprite,lookup,far,near,shifts)
        previous=histories[index&1]
        same=np.zeros(HEIGHT,dtype=np.uint8) if index<2 else np.all(image==previous,axis=1).astype(np.uint8)
        bitmap=bytes(np.packbits(same,bitorder='little'))+b'\x00'
        histories[index&1]=image;skipped_rows+=int(same.sum())
        struct.pack_into('<H',state,27,(symbols['core']&65535)+512+33);state[29]=bitmap[0]
        commands=[struct.pack('<HBH',ram('core')+512,32,data(state)),
            struct.pack('<HBH',ram('core')+512+32,len(bitmap),data(bitmap))]
        for start,end in ((0,WATER_TOP-TOP),(WATER_TOP-TOP,WATER_END-TOP),(WATER_END-TOP,HEIGHT)):
            values=shifts[start:end]
            source=(runs+values[0]*78) if len(set(values))==1 else data(values)
            commands.append(struct.pack('<HBH',shifts_dst+start,len(values),source))
        commands.append(struct.pack('<H',65531))
        if index==0 or lookup!=previous_lookup:
            for count in range(0,768,128):commands.append(struct.pack('<HBH',0x8000+count,128,lookup+320+count))
        commands.append(struct.pack('<HBH',ram('po_scene_offset'),2,data(struct.pack('<H',back))))
        if index==0:
            assert (symbols['render_lines_count']&65535)==(symbols['first_render_line']&65535)+1
            commands.append(struct.pack('<HBH',ram('po_scene_bank'),1,data(b'\x01')))
            commands.append(struct.pack('<HBH',ram('first_render_line'),2,data(bytes(((264-HEIGHT)//2,HEIGHT)))))
        events.append((tick,commands));previous_lookup=lookup
    stream=len(output);assert stream<65536,stream
    for tick,commands in events:
        output+=struct.pack('<H',tick)+b''.join(commands)+struct.pack('<H',65535)
    output+=struct.pack('<HH',480,65533)+bytes(256)
    output+=bytes((-len(output))%512)
    assert len(output)<=65536,('immutable training data must not overlap bank-1 display buffers',len(output))
    struct.pack_into('<I',output,4,len(output));struct.pack_into('<H',output,256,stream)
    output[260:264]=b'RAW1';output[284:288]=b'TRL2'
    assert not any(output[1280:1360]) and not any(output[512+c*256] for c in range(3))
    return output


def encoded_job(raw,bgrows,sprite,lookup,far,near,shifts=None):
    """Independent packed-row model used only to compile row reuse flags."""
    result=np.empty((HEIGHT,80),dtype=np.uint8)
    disp=np.frombuffer(raw,dtype=np.uint8,count=64,offset=lookup).astype(np.uint16)
    table=np.frombuffer(raw,dtype=np.uint8,count=256,offset=lookup+64).astype(np.uint16)
    for row in range(HEIGHT):
        address=struct.unpack_from('<H',raw,bgrows+row*2)[0]+(shifts[row] if shifts is not None else far if row<SPLIT else near)
        result[row]=np.frombuffer(raw,dtype=np.uint8,count=80,offset=address)
        if row<SPLIT:continue
        address,left,count=struct.unpack_from('<HBB',raw,sprite+(row-SPLIT)*4)
        if not count:continue
        packed=np.frombuffer(raw,dtype=np.uint8,count=120,offset=1360+(row-SPLIT)*120)
        bg=np.empty(240,dtype=np.uint16);bg[0::2]=packed>>4;bg[1::2]=packed&15
        packed=np.frombuffer(raw,dtype=np.uint8,count=(count*3+1)//2,offset=address)
        actor=np.empty(len(packed)*2,dtype=np.uint16);actor[0::2]=packed>>4;actor[1::2]=packed&15
        pixels=bg[(np.arange(count*3)+left*3+near*3)%240]
        pixels=np.where(actor[:count*3],actor[:count*3],pixels).reshape(-1,3)
        a,b,c=pixels[:,0],pixels[:,1],pixels[:,2]
        result[row,left:left+count]=((table[((a|(b<<4))+disp[(c<<2)|(a>>2)])&255]+64)&255).astype(np.uint8)
    return result


def ensure_assets(force=False):
    assets=R/'build/training-runtime-assets';assets.mkdir(parents=True,exist_ok=True)
    inputs=['assets/punchout.nes','tools/build_training_runtime_assets.py','tools/capture_training_layers.py',
        'tools/screen_capture.py','tools/build_crowd_assets.py','default/playable/SC8.DAT','default/playable/SC9.DAT']
    hashes={name:hashlib.sha256((R/name).read_bytes()).hexdigest() for name in inputs}
    stamp=assets/'validation.json'
    if not force and stamp.exists():
        previous=json.loads(stamp.read_text())
        if previous.get('inputs')==hashes and all((assets/name).exists() and
            hashlib.sha256((assets/name).read_bytes()).hexdigest()==digest for name,digest in previous['outputs'].items()):
            return previous['scenes']
    reports=[]
    for n,match in ((8,2),(9,6)):
        raw=(R/f'default/playable/SC{n}.DAT').read_bytes()
        data,report=build(raw,match)
        (assets/f'SC{n}.DAT').write_bytes(data)
        reports.append(report);print(report,flush=True)
    stamp.write_text(json.dumps(dict(passed=True,inputs=hashes,scenes=reports,
        outputs={f'SC{n}.DAT':hashlib.sha256((assets/f'SC{n}.DAT').read_bytes()).hexdigest() for n in (8,9)}),indent=2)+'\n')
    return reports


if __name__=='__main__':
    reports=ensure_assets(force=True)
    O=R/'default/training-runtime';O.mkdir(exist_ok=True)
    for n in (8,9):(O/f'SC{n}.DAT').write_bytes((R/f'build/training-runtime-assets/SC{n}.DAT').read_bytes())
    (O/'training-assets.json').write_text(json.dumps(reports,indent=2)+'\n')
