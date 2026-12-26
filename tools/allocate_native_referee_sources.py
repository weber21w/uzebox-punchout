#!/usr/bin/env python3
"""Add all22 heavy referee rows with exact crowd-compatible stable RGB.

Input is the complete rooted source collection. All preexisting referenced
sources keep their IDs, encoded bytes, full normal/tired pixels and origins.
No crowd palette/profile or raster instruction changes. Runtime selection of
the new rows is separate work; these images are not release cartridges.
"""
import argparse,hashlib,json,struct
from collections import defaultdict
from pathlib import Path
from compact_native_sources import packet_for,place
from native_referee_palette import resident,options,extension_capacity
from native_source_graph import pixels
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,default=ROOT/'build/native-collected-sources-allocated-v75')
    p.add_argument('--plans',type=Path,default=ROOT/'build/native-referee-collected-palette-plan-v75')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path.resolve()),actual)==actual,path;bindings[str(path.resolve())]=actual;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed']
        for path,h in v['source_bindings'].items():bind(Path(path),h)
        return v
    previous=report(a.layouts/'validation.json');plans=report(a.plans/'validation.json')
    assert previous['all_metadata_roots_and_foreground_vectors_preserved'] and plans['all_requested_plans_feasible']
    models=[m for m in json.loads(bind(ROOT/'build/native-referee-representation-audit-v74/models.json')) if not m['exact_font_plus_bridge_fits']]
    cases=[]
    for match in range(14):
        for ext in ('bin','json'):bind(a.layouts/f'fight-{match:02}.{ext}')
        plan=json.loads(bind(a.plans/f'plan-{match:02}.json'));assert plan['feasible'] and plan['mode']=='extend' and len(plan['phases'])==22
        data=resident(a.layouts,match);old=data['image'];layout=data['layout'];image=bytearray(old)
        opts=options(models,data['blue']);selected=[row[phase] for row,phase in zip(opts,plan['phases'])]
        normal=bytearray(data['normal']);tired=bytearray(data['tired'])
        _,_,_,codes_by_red,flex=extension_capacity(data);fixed=defaultdict(list)
        for code,red in sorted(codes_by_red.items()):fixed[red].append(code)
        stable={}
        for c in sorted(data['used']):
            word=data['pairs'][c]
            if word[:3]==word[3:]:stable.setdefault(word,c)
        words=set().union(*(opt['words'] for opt in selected));assignments=[]
        for word in sorted(words-set(stable)):
            assert word[:3]==word[3:]
            code=fixed[word[0]].pop(0) if fixed[word[0]] else flex.pop(0)
            assert code not in data['used'] and code not in (0,240,241)
            stable[word]=code;assignments.append(dict(code=code,RGB=list(word[:3])))
            for ch in range(3):normal[ch*256+code]=tired[ch*256+code]=word[ch]
        records=list(data['records']);sources=[]
        for model,opt in zip(models,selected):
            row=bytes(stable[bytes(opt['pixels'][i:i+3])*2] for i in range(0,63,3))+bytes((opt['pixels'][-1]^data['blue'],))
            assert pixels(row,normal,data['blue'])==pixels(row,tired,data['blue'])==opt['pixels']
            # Compare absolute, unclipped geometry, not just the saved crop.
            actual={opt['x']+i:c for i,c in enumerate(opt['pixels']) if c!=data['blue']}
            assert actual==dict(model['points']) and all(c!=data['blue'] for _,c in model['points'])
            rid=records.index(row) if row in records else len(records)
            if rid==len(records):records.append(row)
            sources.append(dict(class_id=model['class_id'],fine=model['fine'],record=rid,x=opt['x'],width=model['width'],pad=opt['pad'],encoded=row.hex()))
        # Existing source rows and font register anchors retain both modes.
        assert records[:len(data['records'])]==data['records']
        assert normal[:5]==data['normal'][:5] and tired[:5]==data['tired'][:5]
        for row in data['records']:
            for before,after in ((data['normal'],normal),(data['tired'],tired)):
                assert pixels(row,before,data['blue'])==pixels(row,after,data['blue'])
        # Simulate the actual shared-red body restore in every crowd profile
        # and both modes. The other two body channels are private pages.
        for palette in (normal,tired):
            for profile in data['profiles']:
                actual=bytearray(palette);actual[64:256]=profile[704:896]
                for run in range(6):
                    at=data['start']+run*6
                    assert len(set(palette[at:at+6]))==1
                    actual[at:at+6]=bytes([palette[at]])*6
                for row in records:assert pixels(row,actual,data['blue'])==pixels(row,palette,data['blue'])
        # New assignments can clear old tired entries only at unused codes.
        patch=next(r for r in layout['regions'] if r['name']=='tired_palette_patch')
        differences=[i for i,(n,t) in enumerate(zip(normal,tired)) if n!=t]
        assert all(normal[i]==0 and tired[i]==134 for i in differences)
        raw=struct.pack('<H',len(differences))+b''.join(struct.pack('<H',i) for i in differences)
        assert len(raw)<=patch['bytes'];image[patch['address']:patch['address']+patch['bytes']]=raw.ljust(patch['bytes'],b'\0')
        image[31744:32512]=normal
        packet=packet_for(records);info=layout['packed_records'];old_regions=list(layout['regions'])
        removed=[r for r in old_regions if r['name'].startswith('direct_records_')];layout['regions']=[r for r in old_regions if r not in removed]
        parts=place(image,layout['regions'],packet,'direct_records',5,21)
        extra=layout['fixed_addresses']['extra'];count=len(records)
        raw=b'PT52'+struct.pack('<HBB',len(packet),len(parts),match)
        for s in parts:raw+=struct.pack('<H',s['logical'])+s['address'].to_bytes(3,'little')+struct.pack('<H',s['bytes'])
        assert len(raw)<=43;image[extra+437:extra+480]=raw.ljust(43,b'\0')
        struct.pack_into('<H',image,extra+26,count);fg=layout['foreground_index'];at=fg['address']
        image[at+5]=max(1,(count-1).bit_length());struct.pack_into('<H',image,at+18,count)
        info.update(bytes=len(packet),records=count,segments=parts)
        allowed=set(range(extra+26,extra+28))|set(range(extra+437,extra+480))|set(range(31744,32512))|{at+5,at+18,at+19}|set(range(patch['address'],patch['address']+patch['bytes']))
        for r in removed+[r for r in layout['regions'] if r not in old_regions]:allowed.update(range(r['address'],r['address']+r['bytes']))
        assert all(x==y or i in allowed for i,(x,y) in enumerate(zip(old,image)))
        for r in old_regions:
            if r in removed or r['name'] in ('extra','body_rgb_tables','tired_palette_patch','native_foreground_index'):continue
            at,n=r['address'],r['bytes'];assert image[at:at+n]==old[at:at+n],(match,r['name'])
        regions=sorted(layout['regions'],key=lambda r:r['address'])
        assert all(x['address']+x['bytes']<=y['address'] for x,y in zip(regions,regions[1:]))
        assert all(0<=r['address']<r['address']+r['bytes']<=131072 and r['address']//65536==(r['address']+r['bytes']-1)//65536 for r in regions)
        layout['used_bytes']=sum(r['bytes'] for r in regions);layout['free_bytes']=131072-layout['used_bytes'];assert len(image)==131072
        layout['sha256']=hashlib.sha256(image).hexdigest()
        layout['referee_sources']=dict(classes=sorted({s['class_id'] for s in sources}),rows=sources,
            all_opaque_pixels_and_absolute_origins_exact=True,old_sources_unchanged=True,
            all_crowd_profiles_normal_tired_red_restore_verified=True,runtime_selected=False)
        for name,raw in ((f'fight-{match:02}.bin',image),(f'fight-{match:02}.json',(json.dumps(layout,indent=2)+'\n').encode()),
                         (f'palette-{match:02}.json',(json.dumps(dict(assignments=assignments,sources=sources),indent=2)+'\n').encode()),
                         (f'collection-{match:02}.json',bind(a.layouts/f'collection-{match:02}.json'))):
            (out/name).write_bytes(raw);bind(out/name)
        # Read the physically stored result through the independent loader.
        loaded=resident(out,match);assert loaded['records']==records and loaded['normal']==normal and loaded['tired']==tired
        item=dict(match=match,old_records=len(data['records']),records=count,new_sources=count-len(data['records']),
            new_palette_codes=len(assignments),packet_bytes=len(packet),packet_growth=len(packet)-len(data['packet']),
            free_bytes=layout['free_bytes'],crowd_profiles=len(data['profiles']),segments=len(parts))
        cases.append(item);print('PASS exact referee resident sources',item,flush=True)
    for name in ('allocate_native_referee_sources.py','compact_native_sources.py','native_referee_palette.py','native_source_graph.py','pack_native_packet_rows.py','build_native_packed_layout.py'):bind(ROOT/'tools'/name)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,production_selected=False,
        source_cache='SC57',source_pair='DP66',foreground_index='FG64',foreground_cache='FC67',profiles=14,capacity=131072,
        referee_heavy_rows=22,old_sources_IDs_bytes_normal_tired_pixels_unchanged=True,
        original_ROM_audio_seed_crowd_profiles_and_crowd_LUT_unchanged=True,old_font_red_anchors_0_to_4_unchanged=True,
        every_crowd_profile_body_red_restore_normal_and_tired_verified=True,
        minimum_free_bytes=min(c['free_bytes'] for c in cases),cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
