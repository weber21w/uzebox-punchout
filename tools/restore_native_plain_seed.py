#!/usr/bin/env python3
"""Spend118B in Sandman to restore the faster original exact entrance seed.

Full-table source collection has removed the capacity reason for RLE. Use
the original NV51 reader and its bounded direct copies rather than adding
decompression to the handoff path. No gameplay/graphics register changes.
"""
import argparse,hashlib,json,struct
from pathlib import Path
from allocate_native_compressed_seed import decoded_seed
from build_native_packed_layout import holes
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,default=ROOT/'build/native-referee-sources-allocated-v75')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path.resolve()),actual)==actual,path;bindings[str(path.resolve())]=actual;return raw
    v=json.loads(bind(a.layouts/'validation.json'));assert v['passed'] and v['capacity']==131072
    for path,h in v['source_bindings'].items():bind(Path(path),h)
    cases=[]
    for match in range(14):
        old=bind(a.layouts/f'fight-{match:02}.bin');layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));image=bytearray(old)
        assert hashlib.sha256(old).hexdigest()==layout['sha256'];assert decoded_seed(old)[0]==match
        seed=decoded_seed(old)[1];removed=[r for r in layout['regions'] if r['name'].startswith('native_video_seed_')]
        layout['regions']=[r for r in layout['regions'] if r not in removed]
        choices=[(hi-lo,lo) for lo,hi in holes(layout['regions']) if hi-lo>=len(seed)];assert choices
        _,address=min(choices);image[address:address+len(seed)]=seed
        layout['regions'].append(dict(name='native_video_seed_0',address=address,bytes=len(seed)))
        directory=layout['fixed_addresses']['extra']+480
        raw=b'NV51'+struct.pack('<HBB',len(seed),1,match)+address.to_bytes(3,'little')+struct.pack('<H',len(seed))
        image[directory:directory+32]=raw.ljust(32,b'\0');assert decoded_seed(image)==(match,seed)
        allowed=set(range(directory,directory+32))|set(range(address,address+len(seed)))
        assert all(x==y or i in allowed for i,(x,y) in enumerate(zip(old,image)))
        regions=sorted(layout['regions'],key=lambda r:r['address'])
        assert all(x['address']+x['bytes']<=y['address'] for x,y in zip(regions,regions[1:]))
        assert all(0<=r['address']<r['address']+r['bytes']<=131072 and r['address']//65536==(r['address']+r['bytes']-1)//65536 for r in regions)
        for r in layout['regions']:
            if r['name'] in ('extra','native_video_seed_0'):continue
            at,n=r['address'],r['bytes'];assert image[at:at+n]==old[at:at+n]
        layout['used_bytes']=sum(r['bytes'] for r in regions);layout['free_bytes']=131072-layout['used_bytes'];assert len(image)==131072
        layout['native_video_seed'].update(format='NV51/VH50',encoded_bytes=292,segments=[dict(logical=0,address=address,bytes=292)])
        layout['sha256']=hashlib.sha256(image).hexdigest()
        for name,raw in ((f'fight-{match:02}.bin',image),(f'fight-{match:02}.json',(json.dumps(layout,indent=2)+'\n').encode()),
                         (f'collection-{match:02}.json',bind(a.layouts/f'collection-{match:02}.json'))):
            (out/name).write_bytes(raw);bind(out/name)
        item=dict(match=match,seed_bytes=292,extra_bytes=292-sum(r['bytes'] for r in removed),free_bytes=layout['free_bytes'])
        cases.append(item);print('PASS restored direct entrance seed',item,flush=True)
    for name in ('restore_native_plain_seed.py','allocate_native_compressed_seed.py','build_native_packed_layout.py'):bind(ROOT/'tools'/name)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(v,extension='NV51',minimum_free_bytes=min(c['free_bytes'] for c in cases),
                original_NV51_reader_required=True,compressed_reader_required=False,seed_cases=cases,
                cases=[dict(old_case,free_bytes=seed_case['free_bytes'],seed_bytes=292) for old_case,seed_case in zip(v['cases'],cases)],source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
