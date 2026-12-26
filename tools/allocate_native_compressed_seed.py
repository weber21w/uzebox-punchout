#!/usr/bin/env python3
"""Allocate exact NZ75 entrance seeds while retaining all other resident data."""
import argparse,hashlib,json,struct
from pathlib import Path
from audit_native_referee import rle,unrle
from build_native_packed_layout import holes
ROOT=Path(__file__).resolve().parents[1]


def decoded_seed(image,directory=31232+480):
    size,count,match=struct.unpack_from('<HBB',image,directory+4)
    raw=b''.join(image[int.from_bytes(image[directory+8+i*5:directory+11+i*5],'little'):
        int.from_bytes(image[directory+8+i*5:directory+11+i*5],'little')+struct.unpack_from('<H',image,directory+11+i*5)[0]] for i in range(count))
    assert len(raw)==size and 1<=count<=4
    if image[directory:directory+4]==b'NZ75':
        raw=unrle(raw);raw=raw[:36]+bytes(raw[36+c*64+i] for i in range(64) for c in range(4))
    else:assert image[directory:directory+4]==b'NV51'
    assert len(raw)==292 and raw[:4]==b'VH50'
    return match,raw


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,default=ROOT/'build/native-stable-foreground-allocated-v72')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        bindings[str(path.resolve())]=actual;return raw
    previous=json.loads(bind(a.layouts/'validation.json'));assert previous['passed'] and previous['capacity']==131072
    for path,h in previous['source_bindings'].items():bind(Path(path),h)
    cases=[]
    for match in range(14):
        old=bind(a.layouts/f'fight-{match:02}.bin');layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        assert hashlib.sha256(old).hexdigest()==layout['sha256'];image=bytearray(old)
        stored,seed=decoded_seed(old);assert stored==match
        transposed=seed[:36]+b''.join(seed[36+c::4] for c in range(4));compressed=rle(transposed);assert unrle(compressed)==transposed
        old_regions=list(layout['regions']);removed=[r for r in old_regions if r['name'].startswith('native_video_seed_')]
        assert sum(r['bytes'] for r in removed)==292
        layout['regions']=[r for r in old_regions if r not in removed]
        choices=[(hi-lo,lo) for lo,hi in holes(layout['regions']) if hi-lo>=len(compressed)];assert choices
        _,at=min(choices);image[at:at+len(compressed)]=compressed
        part=dict(logical=0,address=at,bytes=len(compressed));layout['regions'].append(dict(name='native_video_seed_0',address=at,bytes=len(compressed)))
        directory=layout['fixed_addresses']['extra']+480
        raw=b'NZ75'+struct.pack('<HBB',len(compressed),1,match)+at.to_bytes(3,'little')+struct.pack('<H',len(compressed))
        image[directory:directory+32]=raw.ljust(32,b'\0')
        assert decoded_seed(image)==(match,seed)
        allowed=set(range(directory,directory+32))|set(range(at,at+len(compressed)))
        assert all(x==y or i in allowed for i,(x,y) in enumerate(zip(old,image)))
        for region in old_regions:
            if region in removed or region['name']=='extra':continue
            start,n=region['address'],region['bytes'];assert image[start:start+n]==old[start:start+n]
        regions=sorted(layout['regions'],key=lambda r:r['address'])
        assert all(r['address']//65536==(r['address']+r['bytes']-1)//65536 for r in regions)
        assert all(x['address']+x['bytes']<=y['address'] for x,y in zip(regions,regions[1:]))
        layout['used_bytes']=sum(r['bytes'] for r in regions);layout['free_bytes']=131072-layout['used_bytes'];assert len(image)==131072
        layout['native_video_seed'].update(format='NZ75/columnar-RLE',encoded_bytes=len(compressed),bytes=292,directory_bytes=13,segments=[part])
        layout['sha256']=hashlib.sha256(image).hexdigest()
        for name,data in ((f'fight-{match:02}.bin',image),(f'fight-{match:02}.json',(json.dumps(layout,indent=2)+'\n').encode())):
            (out/name).write_bytes(data);bind(out/name)
        item=dict(match=match,compressed_seed_bytes=len(compressed),saved_bytes=292-len(compressed),free_bytes=layout['free_bytes'],sha256=layout['sha256'])
        cases.append(item);print('PASS exact compressed seed allocation',item,flush=True)
    for path in (Path(__file__),ROOT/'tools/audit_native_referee.py',ROOT/'tools/build_native_packed_layout.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,production_selected=False,
        extension='NZ75',source_pair='DP66',source_cache='SC57',foreground_index='FG64',foreground_cache='FC67',profiles=14,capacity=131072,
        old_pixels_audio_ROM_palettes_and_source_IDs_unchanged=True,original_registers_and_all256_OAM_bytes_retained=True,
        minimum_free_bytes=min(c['free_bytes'] for c in cases),cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
