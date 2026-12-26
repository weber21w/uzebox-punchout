#!/usr/bin/env python3
"""Allocate SC57 single-field sources,10-byte commands and retained pose scratch.

PN52/PT52/NR52/NV51 glyph/source operands and all immutable payload bytes remain
identical. NR52 is relocated physically as needed; old frontend selection is
not supported. No game/cartridge is produced by this component allocator.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from build_native_packed_layout import holes

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    old=json.loads(bind(a.layouts/'validation.json'));assert old['passed'] and old['image_ABI']=='PN52'
    for path,digest in old['source_bindings'].items():bind(Path(path),digest)
    cases=[]
    for case in old['cases']:
        match=case['match'];layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        original=bind(a.layouts/f'fight-{match:02}.bin',case['sha256']);image=bytearray(original);old_regions=list(layout['regions'])
        old_parts=layout['native_row_lookup']['segments']
        lookup=b''.join(original[s['address']:s['address']+s['bytes']] for s in old_parts)
        assert hashlib.sha256(lookup).hexdigest()==layout['native_row_lookup']['stream_sha256']
        removed=[r for r in old_regions if r['name'] in ('command_front','command_back','pose_cache') or r['name'].startswith('native_row_lookup_')]
        layout['regions']=[r for r in old_regions if r not in removed]
        def put(name,raw,at):
            assert all(at+len(raw)<=r['address'] or at>=r['address']+r['bytes'] for r in layout['regions']),(match,name,'overlap')
            assert at//65536==(at+len(raw)-1)//65536
            image[at:at+len(raw)]=raw;layout['regions'].append(dict(name=name,address=at,bytes=len(raw)));return at
        def allocate(name,raw,align=2):
            options=[(hi-lo,(lo+align-1)&~(align-1)) for lo,hi in holes(layout['regions'])
                if ((lo+align-1)&~(align-1))+len(raw)<=hi]
            assert options,(match,name,len(raw),'no hole')
            _,at=min(options);return put(name,raw,at)
        front=put('command_front',bytes(1520),127424);back=put('command_back',bytes(1520),128944)
        pixels=allocate('native_expanded_sources',bytes(3168))
        pose=allocate('pose_cache',bytes(448),8);tags=allocate('native_source_tags',bytes([255])*288)
        parts=[];at=0
        for lo,hi in sorted(holes(layout['regions']),key=lambda p:(-(p[1]-p[0]),p[0])):
            n=min(hi-lo,len(lookup)-at)
            if not n:continue
            put(f'native_row_lookup_{len(parts)}',lookup[at:at+n],lo)
            parts.append(dict(logical=at,address=lo,bytes=n));at+=n
            if at==len(lookup):break
        assert at==len(lookup) and len(parts)<=6,(match,'NR52 relocation',at,len(lookup),len(parts))
        extra=layout['fixed_addresses']['extra'];assert not any(original[extra:extra+312])
        directory=b'NR52'+struct.pack('<HBH',704,len(parts),len(lookup))
        for part in parts:directory+=part['address'].to_bytes(3,'little')+struct.pack('<H',part['bytes'])
        assert len(directory)<=39;image[extra+398:extra+437]=directory.ljust(39,b'\0')
        zero=extra+288;cache=b'SC57'+bytes((match,144,10,0))
        for value in (pixels,tags,zero,front,back,pose):cache+=value.to_bytes(3,'little')
        cache+=struct.pack('<HH',layout['packed_records']['records'],0);assert len(cache)==30
        image[extra:extra+30]=cache;assert image[zero:zero+22]==bytes(22)
        allowed=set(range(extra,extra+30))|set(range(extra+398,extra+437))
        added=[r for r in layout['regions'] if r not in old_regions]
        for region in [*removed,*added]:allowed.update(range(region['address'],region['address']+region['bytes']))
        assert all(x==y or i in allowed for i,(x,y) in enumerate(zip(original,image)))
        ordered=sorted(layout['regions'],key=lambda r:r['address'])
        assert all(x['address']+x['bytes']<=y['address'] for x,y in zip(ordered,ordered[1:]))
        assert b''.join(image[s['address']:s['address']+s['bytes']] for s in parts)==lookup
        # Every previously owned immutable region except relocated metadata
        # is byte-identical. This includes all ROM banks/catalogs/pixels/audio.
        for r in old_regions:
            if r not in removed:assert image[r['address']:r['address']+r['bytes']]==original[r['address']:r['address']+r['bytes']] if r['name']!='extra' else True
        layout['fixed_addresses'].update(command_front=front,command_back=back,pose_cache=pose)
        layout['native_row_lookup'].update(segments=parts,directory_bytes=len(directory))
        layout['native_source_cache']=dict(format='SC57',directory=extra,pixels=pixels,tags=tags,zero=zero,slots=144,
            pixel_bytes=3168,tag_bytes=288,workspace_bytes=448,cache_initially_empty=True)
        layout['command_stride']=10;layout['used_bytes']=sum(r['bytes'] for r in layout['regions'])
        layout['free_bytes']=131072-layout['used_bytes'];assert layout['free_bytes']==case['free_bytes']-3760
        layout['sha256']=hashlib.sha256(image).hexdigest()
        for name,raw in ((f'fight-{match:02}.bin',image),(f'fight-{match:02}.json',(json.dumps(layout,indent=2)+'\n').encode()),
            (f'lookup-{match:02}.bin',lookup)):
            (out/name).write_bytes(raw);bind(out/name)
        item=dict(match=match,sha256=layout['sha256'],free_bytes=layout['free_bytes'],pixels=pixels,tags=tags,
            front=front,back=back,pose_cache=pose,metadata_segments=len(parts));cases.append(item)
        print('PASS SC57 allocation',item,flush=True)
    for path in (Path(__file__),ROOT/'src/PunchOutNativeSourceCache.c',ROOT/'src/PunchOutNativeSourceCache.h',
        ROOT/'src/PlayableNativeSourceCache.c',ROOT/'src/NativeSourceWrite22.s',ROOT/'tools/build_native_packed_layout.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,production_selected=False,
        image_ABI='PN52',source_cache='SC57',metadata_format='NR52',command_stride=10,source_slots=144,
        retained_ROM_graphics_and_audio=True,metadata_operands_unchanged=True,zero_source_bytes_reused_in_extra=True,
        minimum_free_bytes=min(c['free_bytes'] for c in cases),cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
