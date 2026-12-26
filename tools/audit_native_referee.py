#!/usr/bin/env python3
"""Audit every known referee class and exact prospective 128K source costs.

This writes models/plans, not resident images. Palette codes unused by old
body records still require a crowd-consumer audit before any reassignment.
The proposed compressed entrance seed has no selected runtime decoder yet.
"""
import argparse,hashlib,json,struct
from collections import Counter,defaultdict
from pathlib import Path
from build_native_packed_layout import holes
from capture_native_display import unpack,metadata
from extract_chr_graphics import read_ines
from extract_palette_profiles import NES_RGB,rgb_to_uzebox332
from pack_native_packet_rows import restore,span,pack_spans
ROOT=Path(__file__).resolve().parents[1]
COLORS={(1,1):23,(1,3):0,(3,1):255,(3,2):0,(3,3):183}


def rle(data):
    """Shortest literals1..128 or repeated-byte runs2..128, deterministic."""
    cost=[0]*(len(data)+1);choices={}
    for i in range(len(data)-1,-1,-1):
        best=None
        for n in range(1,min(128,len(data)-i)+1):
            item=(1+n+cost[i+n],0,n)
            if best is None or item<best:best=item
        n=1
        while n<128 and i+n<len(data) and data[i+n]==data[i]:n+=1
        for length in range(2,n+1):
            item=(2+cost[i+length],1,length)
            if item<best:best=item
        cost[i]=best[0];choices[i]=best[1:]
    output=bytearray();i=0
    while i<len(data):
        run,n=choices[i];output.append((128 if run else 0)+n-1)
        output.extend(data[i:i+1] if run else data[i:i+n]);i+=n
    return bytes(output)


def unrle(raw):
    output=bytearray();at=0
    while at<len(raw):
        token=raw[at];at+=1;n=(token&127)+1
        if token&128:
            assert at<len(raw);output.extend(raw[at:at+1]*n);at+=1
        else:
            assert n<=len(raw)-at;output.extend(raw[at:at+n]);at+=n
        assert len(output)<=292
    assert len(output)==292
    return bytes(output)


def packet_parts(regions,size):
    parts=[];end=0
    for lo,hi in sorted(holes(regions),key=lambda h:(-(h[1]-h[0]),h[0])):
        begin=end-21 if parts else 0;n=min(hi-lo,size-begin)
        if n<22:continue
        if len(parts)==5:break
        parts.append(dict(logical=begin,address=lo,bytes=n));end=begin+n
        if end==size:return parts
    return None


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for p,h in v['source_bindings'].items():bind(Path(p),h)
        return v
    layouts=ROOT/'build/native-stable-foreground-allocated-v72';report(layouts/'validation.json')
    captures=ROOT/'build/native-roster-display-v54';captured=report(captures/'validation.json')
    assert captured['original_ROM_executed'] and not captured['post_entry_repairs']
    bind(ROOT/'assets/punchout.nes');chr_rom=read_ines(ROOT/'assets/punchout.nes').chr_rom
    keys=json.loads(bind(ROOT/'build/native-glyph-extended-allocated-v54/keys.json'))
    models=[];classes=set();heavy=[]
    for gid,hx in enumerate(keys,1):
        key=bytes.fromhex(hx);flags,bank,n=key[:3]
        if not flags&1:continue
        assert flags&2 and bank==1 and n<=8
        classes.add(gid);packed=0 if flags&128 else (n+3)//4
        palettes=[flags>>2&3]*n if flags&128 else [(key[3+i//4]>>(i%4*2))&3 for i in range(n)]
        for fine in range(8):
            high=flags>>1&1;points=[]
            for col,tile in enumerate(key[3+packed:]):
                at=(bank if high else 0)*4096+tile*16+fine
                for dx in range(8):
                    value=(chr_rom[at]>>(7-dx)&1)|((chr_rom[at+8]>>(7-dx)&1)<<1)
                    if value:points.append((col*8+dx,COLORS[palettes[col],value]))
                if tile in (253,254):high=tile-253
            left=min((x for x,c in points),default=0);right=max((x for x,c in points),default=left-1)
            item=dict(class_id=gid,fine=fine,width=n*8,left=left,span=right-left+1,points=points,
                minimum_font_clocks=4+len(points)*2,exact_font_plus_bridge_fits=7+len(points)*2<=77)
            if not item['exact_font_plus_bridge_fits']:heavy.append(item)
            models.append(item)
    assert len(classes)==46 and len(models)==368 and len(heavy)==22
    model_path=out/'models.json';model_path.write_text(json.dumps(models,indent=2)+'\n');bind(model_path)
    # Check the color roles against every nonblank referee cell in the
    # executed-ROM displays. This is not a fresh whole-game execution proof.
    colors=defaultdict(Counter);types={};snapshots=0
    for c in captured['cases']:
        path=captures/c['snapshot_file'];bind(path,c['sha256'])
        for snap in unpack(path):
            m=metadata(snap);bank=m['high_fe'];snapshots+=1
            for band in (*range(17,23),24):
                nt=int(band==24)
                for col in (range(24,32) if nt else range(8,25)):
                    tile=snap[nt*1024+band*32+col]
                    if tile>=253:continue
                    attr=snap[nt*1024+960+band//4*8+col//4];pal=attr>>(((band&2)<<1)|(col&2))&3
                    if (bank,tile) not in types:
                        at=bank*4096+tile*16
                        types[bank,tile]={v for y in range(8) for x in range(8)
                            if (v:=((chr_rom[at+y]>>(7-x)&1)|((chr_rom[at+y+8]>>(7-x)&1)<<1)))}
                    for value in types[bank,tile]:
                        color=rgb_to_uzebox332(NES_RGB[snap[2304+pal*4+value]&63])
                        assert COLORS[pal,value]==color;colors[pal,value][color]+=1
    cases=[]
    for match in range(14):
        image=bind(layouts/f'fight-{match:02}.bin');layout=json.loads(bind(layouts/f'fight-{match:02}.json'));info=layout['packed_records']
        old_packet=bytearray(info['bytes'])
        for part in info['segments']:old_packet[part['logical']:part['logical']+part['bytes']]=image[part['address']:part['address']+part['bytes']]
        records=[restore(old_packet,i) for i in range(info['records'])];old_count=len(records)
        rgb=bytearray(image[31744:32512]);blue=image[32816];patch=next(r for r in layout['regions'] if r['name']=='tired_palette_patch');at=patch['address']
        bad={struct.unpack_from('<H',image,at+2+i*2)[0] for i in range(struct.unpack_from('<H',image,at)[0])}
        used={code for row in records for code in row[:21]};pixels_by_row=[];needed=set()
        for item in heavy:
            pad=64-item['span'];pixels=bytearray([blue]*64)
            for x,color in item['points']:pixels[pad+x-item['left']]=color
            pixels_by_row.append(pixels);needed.update(bytes(pixels[x:x+3]) for x in range(0,63,3))
        stable={}
        for code in sorted(range(256),key=lambda c:(c not in used,c)):
            if code not in (240,241) and not any(ch*256+code in bad for ch in range(3)):
                triplet=bytes(rgb[ch*256+code] for ch in range(3))
                if triplet in needed:stable.setdefault(triplet,code)
        free=iter(sorted(set(range(256))-used-{i&255 for i in bad}-{240,241}-set(stable.values())))
        assignments=[];source_rows=[]
        for item,pixels in zip(heavy,pixels_by_row):
            pad=64-item['span']
            encoded=[]
            for x in range(0,63,3):
                triplet=bytes(pixels[x:x+3])
                if triplet not in stable:
                    code=next(free);stable[triplet]=code;assignments.append(dict(code=code,RGB=list(triplet)))
                    for ch in range(3):rgb[ch*256+code]=triplet[ch]
                encoded.append(stable[triplet])
            row=bytes(encoded)+bytes((pixels[-1]^blue,));assert row not in records
            for code in row[:21]:assert all(ch*256+code not in bad for ch in range(3))
            decoded=bytes(rgb[ch*256+code] for code in row[:21] for ch in range(3))+bytes((row[21]^blue,));assert decoded==pixels
            source_rows.append(dict(class_id=item['class_id'],fine=item['fine'],record=len(records),
                x=item['left']-pad,width=item['width'],pad=pad,encoded=row.hex()))
            records.append(row)
        assert all(rgb[ch*256+code]==image[31744+ch*256+code] for code in used for ch in range(3))
        trimmed=[span(r) for r in records];pool,offsets=pack_spans(v for p,v in trimmed)
        directory=b''.join(struct.pack('<HB',offsets[v],253 if not v else prefix*(45-prefix)//2+len(v)-1) for prefix,v in trimmed)
        size=12+len(directory)+len(pool);packet=struct.pack('<4s4H',b'TR47',len(records),12,12+len(directory),size)+directory+pool
        assert all(restore(packet,i)==record for i,record in enumerate(records))
        seed=b''.join(image[p['address']:p['address']+p['bytes']] for p in layout['native_video_seed']['segments'])
        assert len(seed)==292 and seed[:4]==b'VH50'
        transposed=seed[:36]+b''.join(seed[36+c::4] for c in range(4));packed_seed=rle(transposed);restored=unrle(packed_seed)
        untransposed=restored[:36]+bytes(restored[36+c*64+i] for i in range(64) for c in range(4));assert untransposed==seed
        regions=[r for r in layout['regions'] if not r['name'].startswith(('direct_records_','native_video_seed_'))]
        choices=[(hi-lo,lo) for lo,hi in holes(regions) if hi-lo>=len(packed_seed)];assert choices
        _,address=min(choices);regions.append(dict(name='PLANNED_compressed_seed',address=address,bytes=len(packed_seed)))
        parts=packet_parts(regions,size);assert parts,(match,'Planned source packet does not fit')
        for i,part in enumerate(parts):regions.append(dict(name=f'PLANNED_packet_{i}',address=part['address'],bytes=part['bytes']))
        sorted_regions=sorted(regions,key=lambda r:r['address']);assert all(x['address']+x['bytes']<=y['address'] for x,y in zip(sorted_regions,sorted_regions[1:]))
        plan=dict(match=match,palette_assignments=assignments,sources=source_rows,compressed_seed=packed_seed.hex(),
            seed_address=address,packet_segments=parts,planned_packet_bytes=size,old_packet_bytes=len(old_packet),
            packet_growth=size-len(old_packet),old_seed_bytes=292,compressed_seed_bytes=len(packed_seed),
            planned_free_bytes=131072-sum(r['bytes'] for r in regions),old_source_records_retained=old_count,
            body_source_pixels_preserved=True,crowd_palette_consumer_safety_verified=False,runtime_decoder_implemented=False)
        path=out/f'plan-{match:02}.json';path.write_text(json.dumps(plan,indent=2)+'\n');bind(path)
        cases.append({k:v for k,v in plan.items() if k not in ('palette_assignments','sources','compressed_seed','packet_segments')})
        print('AUDIT referee source plan',match,'packet+',plan['packet_growth'],'seed',len(packed_seed),'free',plan['planned_free_bytes'],flush=True)
    for path in (Path(__file__),ROOT/'tools/build_native_packed_layout.py',ROOT/'tools/pack_native_packet_rows.py',
        ROOT/'tools/capture_native_display.py',ROOT/'tools/extract_chr_graphics.py',ROOT/'tools/extract_palette_profiles.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    v=dict(passed=True,audit_only=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        known_referee_classes=46,fine_rows=368,exact_font_rows=346,requires_SPI_rows=22,
        maximum_points=max(len(r['points']) for r in models),snapshot_palette_audits=snapshots,
        color_roles={f'{p}:{v}':dict(counts) for (p,v),counts in colors.items()},
        source_colors_separate_from_Mac=True,prospective_sources_fit_all14_with_compressed_seed=True,
        minimum_planned_free_bytes=min(c['planned_free_bytes'] for c in cases),resident_images_written=False,
        crowd_palette_consumer_safety_verified=False,runtime_compressed_seed_decoder_implemented=False,
        actual_AVR_seed_decode_verified=False,field469_handoff_verified=False,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(v,indent=2)+'\n')


if __name__=='__main__':main()
