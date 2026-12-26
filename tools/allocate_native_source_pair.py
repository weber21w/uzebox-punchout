#!/usr/bin/env python3
"""Allocate disjoint second source pixels/tags in each real FG64 128KiB image.

DP66 describes two caches with independent dirty bytes. No frontend or
runtime pairing protocol is selected by this allocator.
"""
import argparse,hashlib,json,struct
from pathlib import Path
from build_native_packed_layout import holes
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('layouts','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or h==expected,path
        bindings[str(path.resolve())]=h;return raw
    prior=json.loads(bind(a.layouts/'validation.json'));assert prior['passed'] and prior['foreground_index']=='FG64'
    for path,h in prior['source_bindings'].items():bind(Path(path),h)
    cases=[]
    for c in prior['cases']:
        match=c['match'];old=bind(a.layouts/f'fight-{match:02}.bin',c['sha256']);image=bytearray(old)
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));old_regions=layout['regions']
        removed=[r for r in old_regions if r['name'].startswith('native_row_lookup_')]
        stream=b''.join(old[s['address']:s['address']+s['bytes']] for s in layout['native_row_lookup']['segments'])
        layout['regions']=[r for r in old_regions if r not in removed]
        def put(name,data,at):
            assert data and at//65536==(at+len(data)-1)//65536
            assert all(at+len(data)<=r['address'] or r['address']+r['bytes']<=at for r in layout['regions'])
            image[at:at+len(data)]=data;layout['regions'].append(dict(name=name,address=at,bytes=len(data)))
        def allocate(name,data):
            options=[(hi-lo,lo) for lo,hi in holes(layout['regions']) if hi-lo>=len(data)]
            assert options,(match,name,'no bank-contained placement')
            _,at=min(options);put(name,data,at);return at
        pixels_b=allocate('native_expanded_sources_back',bytes(3168))
        tags_b=allocate('native_source_tags_back',bytes((255,))*288)
        parts=[];offset=0
        for lo,hi in sorted(holes(layout['regions']),key=lambda r:(-(r[1]-r[0]),r[0])):
            n=min(hi-lo,len(stream)-offset)
            if not n:continue
            put(f'native_row_lookup_{len(parts)}',stream[offset:offset+n],lo)
            parts.append(dict(logical=offset,address=lo,bytes=n));offset+=n
            if offset==len(stream):break
        assert offset==len(stream) and len(parts)<=6,(match,parts,offset,len(stream))
        extra=layout['fixed_addresses']['extra'];descriptor=extra+48
        directory=b'NR52'+struct.pack('<HBH',704,len(parts),len(stream))
        for part in parts:directory+=part['address'].to_bytes(3,'little')+struct.pack('<H',part['bytes'])
        image[extra+398:extra+437]=directory.ljust(39,b'\0')
        layout['native_row_lookup'].update(segments=parts,directory_bytes=len(directory))
        pixels_a=layout['native_source_cache']['pixels'];tags_a=layout['native_source_cache']['tags']
        dirty_a=extra+28;dirty_b=descriptor+26
        raw=b'DP66'+bytes((match,144,22,1))+b''.join(at.to_bytes(3,'little') for at in (pixels_a,tags_a,pixels_b,tags_b,dirty_a,dirty_b))+b'\0\0'
        assert len(raw)==28 and image[descriptor:descriptor+28]==bytes(28)
        image[descriptor:descriptor+28]=raw
        layout['native_source_pair']=dict(format='DP66',directory=descriptor,pixels=[pixels_a,pixels_b],tags=[tags_a,tags_b],dirty=[dirty_a,dirty_b],slots=144,bytes_per_slot=22,front_owner_in_SPI=False)
        assert b''.join(image[s['address']:s['address']+s['bytes']] for s in parts)==stream
        allowed=set(range(extra+398,extra+437))|set(range(descriptor,descriptor+28))
        for r in removed+[r for r in layout['regions'] if r not in old_regions]:allowed.update(range(r['address'],r['address']+r['bytes']))
        assert all(x==y or i in allowed for i,(x,y) in enumerate(zip(old,image)))
        for r in old_regions:
            if r in removed or r['name']=='extra':continue
            at,n=r['address'],r['bytes'];assert image[at:at+n]==old[at:at+n],(match,r['name'])
        regions=sorted(layout['regions'],key=lambda r:r['address']);assert len(image)==131072
        assert all(r['address']+r['bytes']<=131072 for r in regions)
        assert all(x['address']+x['bytes']<=y['address'] for x,y in zip(regions,regions[1:]))
        layout['used_bytes']=sum(r['bytes'] for r in regions);layout['free_bytes']=131072-layout['used_bytes'];assert layout['free_bytes']==c['free_bytes']-3456
        layout['sha256']=hashlib.sha256(image).hexdigest()
        (a.output/f'fight-{match:02}.bin').write_bytes(image);(a.output/f'fight-{match:02}.json').write_text(json.dumps(layout,indent=2)+'\n')
        bind(a.output/f'fight-{match:02}.bin');bind(a.output/f'fight-{match:02}.json')
        row=dict(match=match,sha256=layout['sha256'],free_bytes=layout['free_bytes'],pixel_addresses=[pixels_a,pixels_b],tag_addresses=[tags_a,tags_b],metadata_segments=len(parts))
        cases.append(row);print('PASS paired source allocation',row,flush=True)
    for path in (Path(__file__),ROOT/'tools/build_native_packed_layout.py'):bind(path)
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,production_selected=False,
        foreground_index='FG64',source_cache='SC57',source_pair='DP66',capacity=131072,profiles=14,minimum_free_bytes=min(c['free_bytes'] for c in cases),
        complete_original_ROM_banks_retained=True,all_graphics_rows_and_audio_retained=True,all_old_source_IDs_retained=True,
        glyph_metadata_operands_unchanged=True,old_cache_pixels_and_tags_unchanged=True,per_cache_dirty_bytes=True,
        cache_ownership_protocol_implemented=False,cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
