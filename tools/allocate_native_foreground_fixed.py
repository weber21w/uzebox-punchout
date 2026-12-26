#!/usr/bin/env python3
"""Allocate FG64 indexes and relocate NR52, retaining all other 128KiB assets."""
import argparse,hashlib,json,struct
from pathlib import Path
from build_native_packed_layout import holes
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('layouts','index','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or h==expected,path
        bindings[str(path.resolve())]=h;return raw
    reports=[]
    for folder in (a.layouts,a.index):
        v=json.loads(bind(folder/'validation.json'));assert v['passed']
        for path,h in v['source_bindings'].items():bind(Path(path),h)
        reports.append(v)
    assert reports[0]['foreground_index']=='FG62' and reports[1]['format']=='FG64'
    cases=[]
    for m in range(14):
        old=bind(a.layouts/f'fight-{m:02}.bin');image=bytearray(old)
        layout=json.loads(bind(a.layouts/f'fight-{m:02}.json'));index=bind(a.index/f'index-{m:02}.bin')
        assert index[:4]==b'FG64' and index[4]==m
        old_regions=layout['regions'];removed=[r for r in old_regions if r['name']=='native_foreground_index' or r['name'].startswith('native_row_lookup_')]
        lookup=b''.join(old[s['address']:s['address']+s['bytes']] for s in layout['native_row_lookup']['segments'])
        layout['regions']=[r for r in old_regions if r not in removed]
        def put(name,data,at):
            assert data and at//65536==(at+len(data)-1)//65536
            assert all(at+len(data)<=r['address'] or r['address']+r['bytes']<=at for r in layout['regions'])
            image[at:at+len(data)]=data;layout['regions'].append(dict(name=name,address=at,bytes=len(data)))
        options=[(hi-lo,lo) for lo,hi in holes(layout['regions']) if hi-lo>=len(index)]
        assert options,(m,'No FG64 placement')
        _,at=min(options);put('native_foreground_index',index,at)
        extra=layout['fixed_addresses']['extra'];image[extra+32:extra+43]=b'FG64'+bytes((m,1))+at.to_bytes(3,'little')+struct.pack('<H',len(index))
        parts=[];offset=0
        for lo,hi in sorted(holes(layout['regions']),key=lambda h:(-(h[1]-h[0]),h[0])):
            n=min(hi-lo,len(lookup)-offset)
            if not n:continue
            put(f'native_row_lookup_{len(parts)}',lookup[offset:offset+n],lo)
            parts.append(dict(logical=offset,address=lo,bytes=n));offset+=n
            if offset==len(lookup):break
        assert offset==len(lookup) and len(parts)<=6
        directory=b'NR52'+struct.pack('<HBH',704,len(parts),len(lookup))
        for part in parts:directory+=part['address'].to_bytes(3,'little')+struct.pack('<H',part['bytes'])
        image[extra+398:extra+437]=directory.ljust(39,b'\0')
        layout['native_row_lookup'].update(segments=parts,directory_bytes=len(directory))
        layout['foreground_index'].update(format='FG64',address=at,bytes=len(index))
        assert b''.join(image[s['address']:s['address']+s['bytes']] for s in parts)==lookup
        allowed=set(range(extra+32,extra+43))|set(range(extra+398,extra+437))
        for r in removed+[r for r in layout['regions'] if r not in old_regions]:allowed.update(range(r['address'],r['address']+r['bytes']))
        assert all(x==y or i in allowed for i,(x,y) in enumerate(zip(old,image)))
        for r in old_regions:
            if r in removed or r['name']=='extra':continue
            start,n=r['address'],r['bytes'];assert old[start:start+n]==image[start:start+n],(m,r['name'])
        regions=sorted(layout['regions'],key=lambda r:r['address'])
        assert all(r['address']+r['bytes']<=131072 for r in regions)
        assert all(x['address']+x['bytes']<=y['address'] for x,y in zip(regions,regions[1:]))
        layout['used_bytes']=sum(r['bytes'] for r in regions);layout['free_bytes']=131072-layout['used_bytes']
        assert layout['free_bytes']==reports[1]['cases'][m]['aggregate_free_bytes_after_swap']
        layout['sha256']=hashlib.sha256(image).hexdigest()
        (a.output/f'fight-{m:02}.bin').write_bytes(image)
        (a.output/f'fight-{m:02}.json').write_text(json.dumps(layout,indent=2)+'\n')
        bind(a.output/f'fight-{m:02}.bin');bind(a.output/f'fight-{m:02}.json')
        row=dict(match=m,sha256=layout['sha256'],free_bytes=layout['free_bytes'],index_address=at,index_bytes=len(index),metadata_segments=len(parts))
        cases.append(row);print('PASS FG64 allocation',row,flush=True)
    for path in (Path(__file__),ROOT/'tools/build_native_packed_layout.py'):bind(path)
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,production_selected=False,
        foreground_index='FG64',source_cache='SC57',capacity=131072,profiles=14,
        complete_original_ROM_banks_retained=True,all_graphics_rows_and_audio_retained=True,
        all_old_source_IDs_retained=True,glyph_metadata_operands_unchanged=True,
        minimum_free_bytes=min(c['free_bytes'] for c in cases),cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
