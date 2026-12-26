#!/usr/bin/env python3
"""Collect exact sources rooted by EVERY NR52/FG64 program, not a replay.

Compact IDs and rebind all source consumers; retain every root, accepted key,
full source row in both palette modes, drawing address, origin and priority.
The legacy pose frontend must already be disabled. This is component data,
not a runnable cartridge or proof that the native renderer is complete.
"""
import argparse,hashlib,json,struct
from pathlib import Path
from build_native_packed_layout import holes
from native_referee_palette import resident
from native_row_rebind import rebind
from native_source_graph import resident_graph,metadata_graph,pixels
from pack_native_packet_rows import restore,span,pack_spans
ROOT=Path(__file__).resolve().parents[1]


def packet_for(records):
    trimmed=[span(row) for row in records];pool,offsets=pack_spans(v for _,v in trimmed)
    directory=b''.join(struct.pack('<HB',offsets[v],253 if not v else prefix*(45-prefix)//2+len(v)-1) for prefix,v in trimmed)
    size=12+len(directory)+len(pool);assert size<65536
    packet=struct.pack('<4s4H',b'TR47',len(records),12,12+len(directory),size)+directory+pool
    assert all(restore(packet,i)==row for i,row in enumerate(records))
    return packet


def place(image,regions,raw,name,max_parts,overlap=0):
    end=0;parts=[]
    for lo,hi in sorted(holes(regions),key=lambda h:(-(h[1]-h[0]),h[0])):
        begin=end-overlap if parts else 0;n=min(hi-lo,len(raw)-begin)
        if n<max(1,overlap+1):continue
        assert len(parts)<max_parts,(name,len(raw),end,'Too many segments')
        image[lo:lo+n]=raw[begin:begin+n];parts.append(dict(logical=begin,address=lo,bytes=n))
        regions.append(dict(name=f'{name}_{len(parts)-1}',address=lo,bytes=n));end=begin+n
        if end==len(raw):break
    assert end==len(raw),(name,end,len(raw))
    return parts


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,default=ROOT/'build/native-compressed-seed-allocated-v75')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path.resolve()),actual)==actual,path;bindings[str(path.resolve())]=actual;return raw
    previous=json.loads(bind(a.layouts/'validation.json'));assert previous['passed'] and previous['capacity']==131072
    for path,h in previous['source_bindings'].items():bind(Path(path),h)
    cases=[]
    for match in range(14):
        for ext in ('bin','json'):bind(a.layouts/f'fight-{match:02}.{ext}')
        data=resident(a.layouts,match);old=data['image'];layout=data['layout'];image=bytearray(old)
        assert hashlib.sha256(old).hexdigest()==layout['sha256']
        graph=resident_graph(old,layout);live=sorted(graph['ids']);mapping={rid:i for i,rid in enumerate(live)}
        records=[data['records'][rid] for rid in live];count=len(records);assert records[mapping[graph['zero']]]==bytes(22)
        stream,stats=rebind(b'NR45'+graph['stream'][4:],mapping)
        before=metadata_graph(graph['stream'],lambda rid:data['records'][rid])
        after=metadata_graph(stream,lambda rid:records[rid])
        for k in ('roots','glyphs','header','widths'):assert before[k]==after[k],(match,k)
        assert after['ids']=={mapping[rid] for rid in before['ids']}
        index=bytearray(graph['index'])
        for at in range(graph['vector_start'],len(index),25):
            for y in range(8):
                if not index[at]>>y&1:continue
                off=at+1+y*3;rid=struct.unpack_from('<H',index,off)[0]
                struct.pack_into('<H',index,off,mapping[rid])
                assert records[struct.unpack_from('<H',index,off)[0]]==data['records'][rid]
        index[5]=max(1,(count-1).bit_length());struct.pack_into('<H',index,18,count)
        packet=packet_for(records);info=layout['packed_records'];old_regions=list(layout['regions'])
        removed=[r for r in old_regions if r['name'].startswith(('direct_records_','native_row_lookup_'))]
        layout['regions']=[r for r in old_regions if r not in removed]
        # Packet first: every <=22B span must be contained in one segment.
        parts=place(image,layout['regions'],packet,'direct_records',5,21)
        streams=place(image,layout['regions'],stream,'native_row_lookup',3)
        extra=layout['fixed_addresses']['extra']
        raw=b'PT52'+struct.pack('<HBB',len(packet),len(parts),match)
        for s in parts:raw+=struct.pack('<H',s['logical'])+s['address'].to_bytes(3,'little')+struct.pack('<H',s['bytes'])
        assert len(raw)<=43;image[extra+437:extra+480]=raw.ljust(43,b'\0')
        raw=b'NR52'+struct.pack('<HBH',704,len(streams),len(stream))
        for s in streams:raw+=s['address'].to_bytes(3,'little')+struct.pack('<H',s['bytes'])
        assert len(raw)<=39;image[extra+398:extra+437]=raw.ljust(39,b'\0')
        struct.pack_into('<H',image,extra+26,count);struct.pack_into('<I',image,32792,mapping[graph['zero']])
        fg=layout['foreground_index'];image[fg['address']:fg['address']+fg['bytes']]=index
        info.update(bytes=len(packet),records=count,segments=parts)
        layout['native_row_lookup'].update(segments=streams,stream_bytes=len(stream),directory_bytes=len(raw),stream_sha256=hashlib.sha256(stream).hexdigest())
        new_graph=resident_graph(image,layout)
        assert new_graph['ids']==set(range(count)),(match,'Unexpected orphan or missing source')
        assert new_graph['zero']==mapping[graph['zero']]
        assert b''.join(image[s['address']:s['address']+s['bytes']] for s in streams)==stream
        rebuilt=bytearray(len(packet))
        for s in parts:rebuilt[s['logical']:s['logical']+s['bytes']]=image[s['address']:s['address']+s['bytes']]
        assert rebuilt==packet
        for rid,row in enumerate(records):
            assert restore(rebuilt,rid)==row
            off,code=struct.unpack_from('<HB',packet,12+rid*3)
            literal=span(row)[1]
            if literal:
                logical=12+3*count+off
                assert any(s['logical']<=logical and logical+len(literal)<=s['logical']+s['bytes'] for s in parts)
            for palette in (data['normal'],data['tired']):
                assert pixels(row,palette,data['blue'])==pixels(data['records'][live[rid]],palette,data['blue'])
        allowed=set(range(extra+26,extra+28))|set(range(extra+398,extra+480))|set(range(32792,32796))|set(range(fg['address'],fg['address']+fg['bytes']))
        for r in removed+[r for r in layout['regions'] if r not in old_regions]:allowed.update(range(r['address'],r['address']+r['bytes']))
        assert all(x==y or at in allowed for at,(x,y) in enumerate(zip(old,image)))
        for r in old_regions:
            if r in removed or r['name'] in ('header','extra','native_foreground_index'):continue
            at,n=r['address'],r['bytes'];assert image[at:at+n]==old[at:at+n],(match,r['name'])
        regions=sorted(layout['regions'],key=lambda r:r['address'])
        assert all(x['address']+x['bytes']<=y['address'] for x,y in zip(regions,regions[1:]))
        assert all(0<=r['address']<r['address']+r['bytes']<=131072 and r['address']//65536==(r['address']+r['bytes']-1)//65536 for r in regions)
        layout['used_bytes']=sum(r['bytes'] for r in regions);layout['free_bytes']=131072-layout['used_bytes'];assert len(image)==131072
        layout['sha256']=hashlib.sha256(image).hexdigest()
        layout['source_collection']=dict(all_NR52_roots=True,all_FG64_vectors=True,empty_header=True,legacy_pose_frontend_disabled=True,
            old_records=len(data['records']),live_records=count,removed_unreferenced_records=len(data['records'])-count,
            complete_normal_tired_rows_byte_exact=True,origins_priority_fonts_and_domains_unchanged=True)
        item=dict(match=match,old_records=len(data['records']),records=count,removed_records=len(data['records'])-count,
            metadata_references=stats['references'],metadata_rows=stats['rows_checked'],old_packet_bytes=len(data['packet']),packet_bytes=len(packet),
            old_metadata_bytes=len(graph['stream']),metadata_bytes=len(stream),free_bytes=layout['free_bytes'],segments=len(parts))
        mapping_data=dict(mapping=mapping,roots=dict(metadata=sorted(graph['metadata']['ids']),foreground=sorted(graph['foreground_ids']),zero=graph['zero']),
            removed=sorted(set(range(len(data['records'])))-graph['ids']))
        for name,raw in ((f'fight-{match:02}.bin',image),(f'fight-{match:02}.json',(json.dumps(layout,indent=2)+'\n').encode()),
                         (f'collection-{match:02}.json',(json.dumps(mapping_data,indent=2)+'\n').encode())):
            (out/name).write_bytes(raw);bind(out/name)
        cases.append(item);print('PASS whole-table source collection',item,flush=True)
    for name in ('compact_native_sources.py','native_source_graph.py','native_referee_palette.py','native_row_rebind.py','native_row_predict.py','pack_native_packet_rows.py','build_native_packed_layout.py'):bind(ROOT/'tools'/name)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,production_selected=False,
        source_cache='SC57',source_pair='DP66',foreground_index='FG64',foreground_cache='FC67',profiles=14,capacity=131072,
        all_metadata_roots_and_foreground_vectors_preserved=True,all_reachable_normal_tired_records_byte_exact=True,
        original_ROM_audio_palette_seed_bytes_unchanged=True,source_origins_priority_and_font_addresses_unchanged=True,
        removed_records=sum(c['removed_records'] for c in cases),minimum_free_bytes=min(c['free_bytes'] for c in cases),
        cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
