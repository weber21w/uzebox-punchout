#!/usr/bin/env python3
"""Build new PN54/NR54 immutable-source images in128KiB; prototype ABI only."""
import argparse,hashlib,json,struct,zlib
from pathlib import Path
from build_native_packed_layout import holes
from pack_native_packet_rows import restore
from allocate_native_row_memo import crc16
from native_independent_codec import rebuild
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={};cases=[];all_rows=hashlib.sha256()
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();d=hashlib.sha256(raw).hexdigest();assert h is None or d==h,path
        assert bindings.get(str(path),d)==d,path;bindings[str(path)]=d;return raw
    prior=json.loads(bind(ROOT/'build/native-field-reuse-allocated-v106/validation.json'));assert prior['passed']
    for path,h in prior['source_bindings'].items():bind(path,h)
    for c in prior['cases']:
        m=c['match'];old=bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{m:02}.bin',c['sha256']);layout=json.loads(bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{m:02}.json'));packed=layout['packed_records']
        packet=bytearray(packed['bytes']);coverage=bytearray(len(packet))
        for s in packed['segments']:
            for at,value in enumerate(old[s['address']:s['address']+s['bytes']],s['logical']):
                assert at<len(packet) and (not coverage[at] or packet[at]==value);packet[at]=value;coverage[at]=1
        assert all(coverage)
        records=[restore(bytes(packet),i) for i in range(packed['records'])];expanded=b''.join(records)
        metadata=b''.join(old[s['address']:s['address']+s['bytes']] for s in layout['native_row_lookup']['segments'])
        newmeta,stats=rebuild(metadata,len(records))
        remove=[r for r in layout['regions'] if r['name'].startswith(('direct_records_','native_row_lookup_')) or r['name'] in ('native_expanded_sources','native_expanded_sources_back','native_source_tags','native_source_tags_back')]
        kept=[r for r in layout['regions'] if r not in remove];regions=list(kept);image=bytearray(old)
        _,descriptor=min((hi-lo,lo) for lo,hi in holes(regions) if hi-lo>=64);regions.append(dict(name='immutable_directory',address=descriptor,bytes=64))
        _,meta_at=min((hi-lo,lo) for lo,hi in holes(regions) if hi-lo>=len(newmeta));regions.append(dict(name='independent_metadata',address=meta_at,bytes=len(newmeta)));image[meta_at:meta_at+len(newmeta)]=newmeta
        first=0;segments=[]
        for lo,hi in sorted(holes(regions),key=lambda s:(-(s[1]-s[0]),s[0])):
            count=min(len(records)-first,(hi-lo)//22)
            if not count:continue
            data=expanded[first*22:(first+count)*22];image[lo:lo+len(data)]=data
            segments.append(dict(first_ID=first,rows=count,address=lo,bytes=len(data)));regions.append(dict(name='immutable_source_'+str(len(segments)),address=lo,bytes=len(data)));first+=count
            if first==len(records):break
        assert first==len(records) and 1<=len(segments)<=3
        zero=int.from_bytes(old[32792:32796],'little');assert zero<len(records) and records[zero]==bytes(22)
        directory=bytearray(b'IR54'+bytes((m,1,len(segments),0))+struct.pack('<H',len(records))+meta_at.to_bytes(3,'little')+struct.pack('<HHII',len(newmeta),zero,zlib.crc32(newmeta),zlib.crc32(expanded)))
        assert len(directory)==25
        for s in segments:directory+=struct.pack('<HH',s['first_ID'],s['rows'])+s['address'].to_bytes(3,'little')
        directory+=bytes(62-len(directory));directory+=struct.pack('<H',crc16(directory));assert len(directory)==64
        image[descriptor:descriptor+64]=directory
        pointer=bytearray(b'IR54'+struct.pack('<HBB',len(records),len(segments),m)+descriptor.to_bytes(3,'little')+bytes((64,)))
        pointer+=struct.pack('<H',crc16(pointer))+b'\1';assert len(pointer)==15
        image[31669:31684]=pointer
        image[31630:31644]=b'NR54'+struct.pack('<HBH',704,1,len(newmeta))+meta_at.to_bytes(3,'little')+struct.pack('<H',len(newmeta))
        image[32768:32772]=b'PN54';image[31232:31236]=b'SC54'
        image[31240:31246]=bytes(6)
        zs=next(s for s in segments if s['first_ID']<=zero<s['first_ID']+s['rows']);zero_at=zs['address']+(zero-zs['first_ID'])*22;image[31246:31249]=zero_at.to_bytes(3,'little')
        image[31280:31308]=bytes(28);image[31318]=0 # old pair directory and FG ready invalidated
        allowed={*range(31232,31744),*range(32768,32772)}
        for r in remove:allowed.update(range(r['address'],r['address']+r['bytes']))
        for r in regions:
            if r not in kept:allowed.update(range(r['address'],r['address']+r['bytes']))
        assert len(image)==131072 and all(a==b or i in allowed for i,(a,b) in enumerate(zip(old,image)))
        for r in kept:
            if r['name'] not in ('extra','header'):assert image[r['address']:r['address']+r['bytes']]==old[r['address']:r['address']+r['bytes']],(m,r['name'])
        for i,record in enumerate(records):
            s=next(s for s in segments if s['first_ID']<=i<s['first_ID']+s['rows']);at=s['address']+(i-s['first_ID'])*22
            assert at//65536==(at+21)//65536 and image[at:at+22]==record
            all_rows.update(bytes((m,))+struct.pack('<H',i)+record)
        spans=sorted((r['address'],r['address']+r['bytes']) for r in regions);assert all(a[1]<=b[0] for a,b in zip(spans,spans[1:]))
        layout['retired_native_formats']={k:layout[k] for k in ('packed_records','native_row_lookup','native_source_cache','native_source_pair')};layout.pop('packed_records');layout.pop('native_source_cache');layout.pop('native_source_pair')
        layout.update(image_ABI='PN54',regions=regions,used_bytes=sum(r['bytes'] for r in regions),free_bytes=131072-sum(r['bytes'] for r in regions),sha256=hashlib.sha256(image).hexdigest())
        layout['native_row_lookup']=dict(format='NR54',directory=31630,segments=[dict(logical=0,address=meta_at,bytes=len(newmeta))],stream_bytes=len(newmeta),stream_sha256=hashlib.sha256(newmeta).hexdigest(),required_lookup='PO_NativeRowExtended_Find',required_decoder='PO_NativeIndependent_Decode')
        layout['immutable_sources']=dict(format='IR54',pointer_directory=31669,directory=descriptor,rows=len(records),row_bytes=22,zero_ID=zero,zero_address=zero_at,segments=segments,rows_crc32=zlib.crc32(expanded),metadata_crc32=zlib.crc32(newmeta))
        for suffix,data in (('bin',bytes(image)),('json',(json.dumps(layout,indent=2)+'\n').encode())):
            path=out/f'fight-{m:02}.{suffix}';path.write_bytes(data);bind(path)
        cases.append(dict(match=m,rows=len(records),metadata=stats,source_segments=len(segments),free_bytes=layout['free_bytes'],sha256=layout['sha256']))
        print('BUILT PN54',m,'records',len(records),'metadata',len(newmeta),'free',layout['free_bytes'],flush=True)
    assert all_rows.hexdigest()=='ae3315a0471e1952e0554c26aea01f902dbf29efaa8dc85bf8a5b4135e620838'
    for path in (Path(__file__),ROOT/'tools/native_independent_codec.py',ROOT/'tools/native_row_predict.py',ROOT/'tools/pack_native_packet_rows.py',ROOT/'tools/build_native_packed_layout.py',ROOT/'tools/allocate_native_row_memo.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,production_selected=False,capacity=131072,image_ABI='PN54',metadata_format='NR54',source_format='IR54',profiles=14,all_source_records_byte_exact=True,all_metadata_graph_edges_rebound=True,all_metadata_programs_semantically_exact=True,all_other_graphics_audio_ROM_assets_unchanged=True,minimum_free_bytes=min(c['free_bytes'] for c in cases),row_digest=all_rows.hexdigest(),runtime_implemented=False,field469_verified=False,whole_bout_pacing_verified=False,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS PN54 all14;',result['minimum_free_bytes'],'minimum free bytes',flush=True)
if __name__=='__main__':main()
