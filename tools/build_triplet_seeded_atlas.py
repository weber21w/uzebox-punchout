"""Bake immutable crowd records into existing atlas gaps, without new RAM."""
import hashlib,json,struct
from pathlib import Path
from triplet_crowd_seeds import record
from probe_128k_round_buffers import ROOT

OUT=ROOT/'build/128k-triplet-seeded'
SPEC=ROOT/'src/triplet_crowd_seed_keys.json'
EXTRA=31232


def main():
    OUT.mkdir(exist_ok=True);cart=(ROOT/'default/PUNCHOUT.UZE').read_bytes();reports=[]
    spec=json.loads(SPEC.read_text());assert spec['source_cartridge_sha256']==hashlib.sha256(cart).hexdigest()
    keys={int(k):[tuple(v) for v in values] for k,values in spec['matches'].items()}
    (OUT/'validation.json').write_text(json.dumps(dict(passed=False,status='building'))+'\n')
    for match in range(14):
        source=ROOT/f'build/128k-triplet-atlas/fight-{match:02}.bin'
        original=source.read_bytes();image=bytearray(original)
        base=json.loads(source.with_suffix('.json').read_text());regions=base['regions'][:]
        packets=[record(cart,match,pose,top,x,image[65536:72704]) for pose,top,x in keys.get(match,[])]
        holes=[];end=0
        for region in sorted(regions,key=lambda r:r['address']):
            if region['address']>end:holes.append((end,region['address']-end))
            end=max(end,region['address']+region['bytes'])
        if end<131072:holes.append((end,131072-end))
        total=sum(len(packet) for packet,_ in packets);entries=[]
        split=[]
        for at,n in holes:
            while n:
                take=min(n,65536-(at&65535));split.append((at,take));at+=take;n-=take
        for packet,item in sorted(packets,key=lambda p:-len(p[0])):
            candidates=[(n,at,i) for i,(at,n) in enumerate(split) if n>=len(packet)]
            assert candidates,(match,item,split)
            n,at,i=min(candidates);image[at:at+len(packet)]=packet;entries.append(dict(item,address=at))
            regions.append(dict(name=f"crowd_seed_{item['pose']}_{item['top']}_{item['x']}",address=at,bytes=len(packet)))
            split[i]=(at+len(packet),n-len(packet))
        entries.sort(key=lambda r:(r['pose'],r['top'],r['x']))
        directory=bytearray([len(entries)])
        for item in entries:
            directory+=struct.pack('<BBh',item['pose'],item['x']&255,item['top'])+item['address'].to_bytes(3,'little')
        assert len(directory)<=118
        image[EXTRA+394:EXTRA+394+len(directory)]=directory
        assert image[EXTRA:EXTRA+394]==original[EXTRA:EXTRA+394]
        # Every changed byte is either in the formerly unused extra-header
        # tail or an allocation proved disjoint from all original regions.
        allowed=set(range(EXTRA+394,EXTRA+394+len(directory)))
        for item in entries:allowed.update(range(item['address'],item['address']+item['bytes']))
        assert all(a==b or i in allowed for i,(a,b) in enumerate(zip(image,original)))
        for region in base['regions']:
            lo,hi=region['address'],region['address']+region['bytes']
            if not lo<=EXTRA+394<hi:assert image[lo:hi]==original[lo:hi]
        used=base['used_bytes']+total
        report=dict(passed=True,match=match,capacity=131072,used_bytes=used,free_bytes=131072-used,
            entries=entries,seed_bytes=total,directory_bytes=len(directory),regions=regions,
            image_sha256=hashlib.sha256(image).hexdigest(),source_image_sha256=hashlib.sha256(original).hexdigest(),
            all_original_assets_preserved=True,runtime_integrated=False,mac_relocation_required=True)
        (OUT/f'fight-{match:02}.bin').write_bytes(image)
        (OUT/f'fight-{match:02}.json').write_text(json.dumps(report,indent=2)+'\n');reports.append(report)
    report=dict(passed=True,matches=14,seeded_matches=sorted(keys),entries=sum(len(r['entries']) for r in reports),
        seed_bytes=sum(r['seed_bytes'] for r in reports),minimum_free_bytes=min(r['free_bytes'] for r in reports),
        capacity=131072,all_original_assets_preserved=True,runtime_integrated=False,
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'tools/triplet_crowd_seeds.py',SPEC)},
        images=[dict(match=r['match'],sha256=r['image_sha256']) for r in reports])
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='images'},indent=2))


if __name__=='__main__':main()
