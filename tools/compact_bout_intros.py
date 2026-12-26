"""Crop resident intro HUD and patches without changing audio or event times."""
import hashlib,json,struct
from pathlib import Path
from resident_lz import unpack,_convert,_optimal
from resident_deflate import pack as deflate
R=Path(__file__).resolve().parents[1]
RANGES=((1280+20*80,1280+44*80,1280),(1280+48*80,1280+224*80,1280+24*80))
def packed_length(data,size):
    at=produced=0
    while produced<size:
        flags=data[at];at+=1
        for bit in range(8):
            if produced==size:break
            if flags&(1<<bit):
                token=int.from_bytes(data[at:at+2],'little');at+=2;n=(token>>14)+3
                if n==6:n+=data[at];at+=1
                produced+=n
            else:at+=1;produced+=1
    assert produced==size
    return at

def compact_intro(data,hud_rows=24):
    if hud_rows==16:return compact_intro16(data)
    assert hud_rows==24
    cache=R/'build/compact-intros';cache.mkdir(exist_ok=True)
    key=hashlib.sha256(Path(__file__).read_bytes()+data).hexdigest();path=cache/(key+'.bin')
    if path.exists():return path.read_bytes()
    raw=bytearray(data);command=struct.unpack_from('<H',raw,256)[0];history=struct.unpack_from('<I',raw,258)[0]
    window=struct.unpack_from('<H',raw,266)[0];blocks=struct.unpack_from('<H',raw,270)[0]
    stream=unpack(raw[command:command+packed_length(raw[command:history],blocks*256)],blocks*256);output=bytearray();at=0;frames=0
    before=bytearray(raw[1280:19840]);after=bytearray(before[20*80:44*80]+before[48*80:224*80]);raw[1280:19840]=after+bytes(32*80)
    palette=bytearray(raw[512:1280]);new_palette=bytearray(palette)
    while True:
        output+=stream[at:at+2];at+=2;previous=new_previous=0
        if stream[at]==255:output.append(255);break
        while stream[at]:
            n,delta=struct.unpack_from('<BH',stream,at);at+=3;dst=(previous+delta)&65535;payload=stream[at:at+n];at+=n;previous=dst+n
            spans=[]
            if dst&32768:
                palette[dst&32767:(dst&32767)+n]=payload
                spans=[(dst,payload)]
            else:
                before[dst-1280:dst-1280+n]=payload
                for lo,hi,new in RANGES:
                    left=max(dst,lo);right=min(dst+n,hi)
                    if left<right:spans.append((new+left-lo,payload[left-dst:right-dst]))
            for target,value in spans:
                output+=struct.pack('<BH',len(value),(target-new_previous)&65535)+value;new_previous=target+len(value)
                if target&32768:new_palette[target&32767:(target&32767)+len(value)]=value
                else:after[target-1280:target-1280+len(value)]=value
        at+=1;output.append(0);frames+=1
        assert after==before[20*80:44*80]+before[48*80:224*80] and palette==new_palette
    padded=output+bytes((-len(output))%256)
    packed=_convert(deflate(bytes(padded),13 if window<16384 else 14))
    if command+len(packed)>history:
        packed=_optimal(bytes(padded),14,min(window,16384))
    assert unpack(packed,len(padded))==padded
    assert command+len(packed)<=history,(len(packed),history-command)
    raw[command:history]=packed+bytes(history-command-len(packed))
    struct.pack_into('<H',raw,270,len(padded)//256);raw[280:284]=b'HUD2'
    assert raw[19840:command]==data[19840:command] and raw[history:]==data[history:]
    path.write_bytes(raw);path.with_suffix('.json').write_text(json.dumps(dict(passed=True,frames=frames+1,display_lines=200,audio_unchanged=True,timestamps_unchanged=True,events_bytes=len(packed)),indent=2))
    return bytes(raw)


def compact_intro16(data):
    """Keep native deadlines/audio; bake the editable HUD into every patch."""
    import compact_hud
    from build_bout_intros import changes
    cache=R/'build/compact-intros';cache.mkdir(exist_ok=True)
    key=hashlib.sha256(Path(__file__).read_bytes()+Path(compact_hud.__file__).read_bytes()+compact_hud.SOURCE.read_bytes()+data).hexdigest()
    path=cache/(key+'.bin')
    if path.exists():return path.read_bytes()
    raw=bytearray(data);command=struct.unpack_from('<H',raw,256)[0];history=struct.unpack_from('<I',raw,258)[0]
    window=struct.unpack_from('<H',raw,266)[0];blocks=struct.unpack_from('<H',raw,270)[0]
    stream=unpack(raw[command:command+packed_length(raw[command:history],blocks*256)],blocks*256)
    palette=bytearray(raw[512:1280]);pixels=bytearray(raw[1280:19840]);output=bytearray();at=0;frames=0
    previous_palette=previous_pixels=None
    def transform():
        nonlocal previous_palette,previous_pixels
        rgb=bytes(palette[c*256+v] for v in pixels for c in range(3))
        desired=compact_hud.crop_rgb(rgb)
        codes=bytearray(pixels[20*80:36*80]+pixels[48*80:224*80])
        new_palette=bytearray(palette)
        lookup={bytes(palette[c*256+i] for c in range(3)):i for i in range(256)}
        protected=set(codes)|set(previous_pixels or b'')
        for i in range(16*80):
            triple=desired[i*3:i*3+3]
            if triple==bytes(new_palette[c*256+codes[i]] for c in range(3)):continue
            if triple not in lookup:
                slot=next((v for v in range(256) if v not in protected),None)
                assert slot is not None,'No safe intro palette slot for edited HUD'
                old=bytes(new_palette[c*256+slot] for c in range(3))
                if lookup.get(old)==slot:del lookup[old]
                for c in range(3):new_palette[c*256+slot]=triple[c]
                lookup[triple]=slot;protected.add(slot)
            codes[i]=lookup[triple];protected.add(codes[i])
        assert bytes(new_palette[c*256+v] for v in codes for c in range(3))==desired
        if previous_pixels is None:
            raw[512:1280]=new_palette
            raw[1280:19840]=codes+bytes(40*80)
        else:
            previous=0
            spans=[(32768+a,p) for a,p in changes(previous_palette,new_palette,3)]
            spans += [(1280+a,p) for a,p in changes(previous_pixels,codes,6)]
            for dst,value in spans:
                output.extend(struct.pack('<BH',len(value),(dst-previous)&65535)+value);previous=dst+len(value)
            output.append(0)
        previous_palette,previous_pixels=bytes(new_palette),bytes(codes)
    transform()
    while True:
        output+=stream[at:at+2];at+=2
        if stream[at]==255:output.append(255);break
        previous=0
        while stream[at]:
            n,delta=struct.unpack_from('<BH',stream,at);at+=3;dst=(previous+delta)&65535
            payload=stream[at:at+n];at+=n;previous=dst+n
            if dst&32768:palette[dst&32767:(dst&32767)+n]=payload
            else:pixels[dst-1280:dst-1280+n]=payload
        at+=1;transform();frames+=1
    padded=output+bytes((-len(output))%256)
    packed=_convert(deflate(bytes(padded),13 if window<16384 else 14))
    if command+len(packed)>history:packed=_optimal(bytes(padded),14,min(window,16384))
    assert unpack(packed,len(padded))==padded
    assert command+len(packed)<=history,(len(packed),history-command)
    raw[command:history]=packed+bytes(history-command-len(packed))
    struct.pack_into('<H',raw,270,len(padded)//256);raw[280:284]=b'HUD3'
    assert raw[19840:command]==data[19840:command] and raw[history:]==data[history:]
    path.write_bytes(raw);path.with_suffix('.json').write_text(json.dumps(dict(passed=True,frames=frames+1,display_lines=192,audio_unchanged=True,timestamps_unchanged=True,events_bytes=len(packed)),indent=2))
    return bytes(raw)


def crowd_tail_capacity(match):
    """Free bank-3 tail after the live intro history, in complete sectors."""
    data=(R/f'default/playable/SC{68+match}.DAT').read_bytes()
    history=struct.unpack_from('<I',data,258)[0]
    window=struct.unpack_from('<H',data,266)[0]
    # The last five history pages reuse the consumed scene header/palette.
    history_end=history+window-1280
    assert 65536<=history_end<=131072
    return (131072-history_end-12288)//512*512
