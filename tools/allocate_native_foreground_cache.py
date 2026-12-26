#!/usr/bin/env python3
"""Allocate exact foreground-input reuse in the real paired128KiB layouts.

FC67 uses200 spare bytes in the existing512-byte extension and49 newly
allocated bytes. No ROM, graphics, audio, metadata or existing mutable region
is relocated. A valid flag is never set in the distributed seed image.
"""
import argparse,hashlib,json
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
    prior=json.loads(bind(a.layouts/'validation.json'));assert prior['passed'] and prior['source_pair']=='DP66'
    for path,h in prior['source_bindings'].items():bind(Path(path),h)
    cases=[]
    for c in prior['cases']:
        match=c['match'];old=bind(a.layouts/f'fight-{match:02}.bin',c['sha256']);image=bytearray(old)
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));extra=layout['fixed_addresses']['extra'];directory=extra+76
        assert image[directory:extra+288]==bytes(212)
        options=[(hi-lo,lo) for lo,hi in holes(layout['regions']) if hi-lo>=49];assert options
        _,tail=min(options);assert tail//65536==(tail+48)//65536
        image[tail:tail+49]=bytes(49);layout['regions'].append(dict(name='native_foreground_snapshot_tail',address=tail,bytes=49))
        raw=b'FC67'+bytes((match,1))+tail.to_bytes(3,'little')+bytes(3);assert len(raw)==12
        image[directory:directory+12]=raw
        layout['native_foreground_cache']=dict(format='FC67',directory=directory,valid=directory+10,
            snapshot_bytes=249,inline_address=directory+12,inline_bytes=200,tail_address=tail,tail_bytes=49,
            exact_OAM_bytes=244,configuration_bytes=5,hash_only=False)
        allowed=set(range(directory,directory+12))|set(range(tail,tail+49))
        assert all(x==y or i in allowed for i,(x,y) in enumerate(zip(old,image)))
        regions=sorted(layout['regions'],key=lambda r:r['address']);assert all(x['address']+x['bytes']<=y['address'] for x,y in zip(regions,regions[1:]))
        assert len(image)==131072
        layout['used_bytes']+=49;layout['free_bytes']-=49;layout['sha256']=hashlib.sha256(image).hexdigest()
        (a.output/f'fight-{match:02}.bin').write_bytes(image);(a.output/f'fight-{match:02}.json').write_text(json.dumps(layout,indent=2)+'\n')
        bind(a.output/f'fight-{match:02}.bin');bind(a.output/f'fight-{match:02}.json')
        row=dict(match=match,sha256=layout['sha256'],free_bytes=layout['free_bytes'],tail=tail);cases.append(row);print('PASS exact foreground cache allocation',row,flush=True)
    for path in (Path(__file__),ROOT/'tools/build_native_packed_layout.py'):bind(path)
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,production_selected=False,
        source_cache='SC57',source_pair='DP66',foreground_index='FG64',foreground_cache='FC67',profiles=14,capacity=131072,
        new_allocated_bytes=49,reused_extension_bytes=212,minimum_free_bytes=min(c['free_bytes'] for c in cases),
        original_ROM_graphics_audio_and_metadata_unchanged=True,cache_initially_invalid=True,cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
