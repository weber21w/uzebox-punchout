"""Concrete 128 KiB fight-phase layout for the prepared-pose diagnostic.

This budgets crowd buffers/cache too; it is not an integrated game or intro image.
"""
from pathlib import Path
import hashlib
import json
import struct

R=Path(__file__).resolve().parents[1]
P=R/'default/128k-packing-prototype'
O=R/'default/128k-prefetch-prototype'
O.mkdir(exist_ok=True)
reports=[]
for match in range(14):
    original=json.loads((P/f'{match:02}.json').read_text())
    source=(P/f'F{match:02}.bin').read_bytes()
    image=bytearray(131072)
    regions={k:original['regions'][k] for k in ('common','ring','directory','virtual_fight','crowd_profiles')}
    for name,r in regions.items():
        assert r['offset']+r['bytes']<=90112
        image[r['offset']:r['offset']+r['bytes']]=source[r['offset']:r['offset']+r['bytes']]
    for name,offset,size in [('prepared_poses_4',90112,6144),('decoded_pages_96',96256,24576),
                              ('virtual_page_map',120832,512),('page_tags',121344,192),
                              ('crowd_front',121536,2624),('crowd_back',124160,2624),
                              ('rendered_crowd_cache_2',126784,2048)]:
        regions[name]=dict(offset=offset,bytes=size)
    spans=sorted((r['offset'],r['offset']+r['bytes']) for r in regions.values())
    assert all(0<=a<b<=131072 for a,b in spans)
    assert all(a[1]<=b[0] for a,b in zip(spans,spans[1:]))
    for name in ('virtual_page_map','page_tags'):
        r=regions[name];image[r['offset']:r['offset']+r['bytes']]=bytes([255])*r['bytes']
    header=bytearray(b'P128'+struct.pack('<HHII',2,len(regions),match,2))
    for name,r in regions.items():header+=struct.pack('<24sII',name.encode(),r['offset'],r['bytes'])
    assert len(header)<=512
    at=regions['directory']['offset'];image[at:at+512]=header.ljust(512,b'\0')
    occupied=max(b for a,b in spans)
    report=dict(match=match,regions=regions,occupied_extent=occupied,tail_free=131072-occupied,
                unallocated_bytes=131072-sum(r['bytes'] for r in regions.values()),
                image_sha256=hashlib.sha256(image).hexdigest(),
                scope='Fight storage only. Native intro overlay and active scanout integration remain unverified.')
    (O/f'F{match:02}.bin').write_bytes(image)
    (O/f'{match:02}.json').write_text(json.dumps(report,indent=2)+'\n')
    reports.append(report)
(O/'layout-validation.json').write_text(json.dumps(dict(passed=True,matches=reports),indent=2)+'\n')
print('All 14 prepared-pose fight images fit 128 KiB; tail free:',min(r['tail_free'] for r in reports))
