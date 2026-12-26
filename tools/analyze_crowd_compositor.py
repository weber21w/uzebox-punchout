"""Offline feasibility probe, not an AVR renderer or a hardware speed claim.

Decode the real resident opponent atlas, restore a clean ring, and composite
transparent opponent pixels before triplet scanout, as SFA2 does before its
packed-pixel scanout. Exercise every resident pose and all triplet alignments.
"""
from pathlib import Path
import json,struct,sys
from PIL import Image

R=Path(__file__).resolve().parents[1];O=R/'default/playable'
out=Path(sys.argv[1]) if len(sys.argv)>1 else O/'crowd-compositor-prototype'
out.mkdir(parents=True,exist_ok=True)

def decode(stream,height):
    pos=0;planes=[]
    for channel in range(3):
        values=[]
        while len(values)<height:
            token=stream[pos];pos+=1
            if token&128:
                distance=stream[pos];pos+=1
                assert 0<distance<=len(values)
                for _ in range((token&127)+3):values.append(values[-distance])
            else:
                assert token;values.extend(stream[pos:pos+token]);pos+=token
        assert len(values)==height
        total=0;plane=[]
        for v in values:total=(total+v)&255;plane.append(total)
        planes.append(plane)
    assert pos==len(stream)
    return list(zip(*planes))

lookup=[bytes(v) for v in json.loads((O/'ring-spi-report.json').read_text())['lookup']]
reports=[];cases=0;pixels=0;worst=0
for match in range(14):
    pf=(O/f'PF{match:02}.DAT').read_bytes();height=pf[12];palette=pf[48:64]
    base=struct.unpack_from('<I',pf,32)[0]-32768
    # Keep the current 80-row background for an exact existing-format comparison.
    clean=b''.join(lookup[v] for v in (O/f'ring-spi-{match:02}.bin').read_bytes()[:6400])
    maximum=0;poses=sorted(set(pf[64:320])-{255});writes=0
    for pose in poses:
        offset,size=struct.unpack_from('<HH',pf,320+pose*4)
        commands=decode(pf[base+offset:base+offset+size],height)
        rows=[]
        for low,high,x in commands:
            address=low+(high<<8)+((x>>7)<<16)-32768
            encoded=pf[address:address+32];assert len(encoded)==32
            # Index zero is the resident atlas's floor/transparent key.
            rows.append(((x&127)+24,[(dx,palette[v]) for i,b in enumerate(encoded) for dx,v in ((i*2,b>>4),(i*2+1,b&15)) if v]))
        for top in (0,16,32,48,64):
            for shift in range(3):
                frame=bytearray(clean)
                for y,(x,row) in enumerate(rows,top):
                    if not 48<=y<80:continue # Protect HUD; preserve the original clipping plane.
                    for dx,color in row:
                        px=x+shift+dx
                        if 0<=px<240:frame[y*240+px]=color;writes+=1
                triples=[bytes(frame[i:i+3]) for i in range(0,len(frame),3)]
                codebook=sorted(set(triples));maximum=max(maximum,len(codebook));worst=max(worst,len(codebook))
                if len(codebook)<=256:
                    ids={v:i for i,v in enumerate(codebook)};packed=bytes(ids[t] for t in triples)
                    assert b''.join(codebook[v] for v in packed)==frame
                cases+=1;pixels+=len(frame)
                if match==6 and pose==poses[0] and top==0 and shift==0:
                    im=Image.new('RGB',(240,80));im.putdata([((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85) for v in frame]);im.save(out/'bull-over-crowd.png')
        
    reports.append(dict(match=match,poses=len(poses),maximum_triplets=maximum,opaque_pixels_composited=writes))
report=dict(passed=worst<=256,cases=cases,pixels_checked=pixels,maximum_triplets=worst,
    current_lookup_entries=len(lookup),current_lookup_limit=108,full_lookup_sram_bytes=768,
    upper_framebuffer_bytes=6400,extra_clean_upper_copy_bytes=6400,
    extra_clean_crowd_only_bytes=2560,
    full_framebuffer_bytes=18560,two_full_framebuffers_bytes=37120,
    spi_byte_clocks=16,current_pixel_clocks=6,sfa2_pixel_clocks=9,
    direct_sfa2_240_pixel_clocks=2160,current_240_pixel_clocks=1440,
    scanline_clocks=1820,matches=reports,
    scope='Pixel/codebook feasibility only. Rebuild dictionaries/palettes safely, dirty-span timing, SPI lifetimes and AVR flash/stack fit remain unimplemented. Current background and atlas coverage used; not a complete native intro reconstruction.')
(out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
