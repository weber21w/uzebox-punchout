#!/usr/bin/env python3
"""Review measured cycle limits and exact permanent-row capacity; no runtime edits."""
import hashlib,json,re,struct
from pathlib import Path
from build_native_packed_layout import holes
from pack_native_packet_rows import restore
from native_row_predict import decode
ROOT=Path(__file__).resolve().parents[1]
def main():
    bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(ROOT/path));assert d['passed'],path
        for p,h in d.get('source_bindings',{}).items():bind(p,h)
        return d
    performance=report('build/native-field-reuse-performance-v109.json')
    isr=report('build/native-direct-isr-check-v56/validation.json')
    repeat=report('build/native-field-reuse-potential-v106.json')
    alloc=report('build/native-field-reuse-allocated-v106/validation.json')
    core=report('build/native-motion-verification-v102.json')
    fit=json.loads(bind(ROOT/'build/native-field-reuse-packed-gcc16-v109/fit.json'));assert fit['passed'] and fit['allocated_flash_bytes']==64848
    make=bind(ROOT/'Makefile').decode();cpu=int(re.search(r'F_CPU=(\d+)UL',make).group(1))
    raster=isr['cases'][0]['cycles'];assert raster==352833 and all(c['cycles']==raster for c in isr['cases'])
    nominal=cpu/60;optimistic=nominal-raster;assert round(optimistic)==124440
    measured=[]
    for c in performance['fields']:
        measured.append(dict(suite=c['suite'],match=c['match'],tired=c['tired'],snapshot=c['snapshot'],buffer=c['buffer'],cached=c['cached'],preparation_clocks=c['clocks'],milliseconds=1000*c['clocks']/cpu,ratio_to_optimistic_window=c['clocks']/optimistic,serial_floor=c['SPI_traffic']['serial_hardware_floor_clocks'],serial_floor_exceeds_window=c['SPI_traffic']['serial_hardware_floor_clocks']>optimistic,SPI_transfers=c['SPI_traffic']['transfers']))
    misses=[c for c in measured if not c['cached']];hits=[c for c in measured if c['cached']]
    assert len(misses)==len(hits)==64 and all(c['serial_floor_exceeds_window'] for c in misses)
    profiles=[];metadata_profiles=[];record_digest=hashlib.sha256();all_bank_fit=True
    for c in alloc['cases']:
        match=c['match'];raw=bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{match:02}.bin',c['sha256']);layout=json.loads(bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{match:02}.json'))
        packed=layout['packed_records'];blob=bytearray(packed['bytes']);seen=bytearray(len(blob))
        for s in packed['segments']:
            data=raw[s['address']:s['address']+s['bytes']]
            for i,v in enumerate(data,s['logical']):
                assert i<len(blob)
                if seen[i]:assert blob[i]==v
                blob[i]=v;seen[i]=1
        assert all(seen) and blob[:4]==b'TR47' and struct.unpack_from('<H',blob,4)[0]==packed['records']
        records=[restore(bytes(blob),i) for i in range(packed['records'])];assert all(len(r)==22 for r in records)
        # Remove ONLY the old compressed record storage. Preserve dynamic
        # source caches/tags, CF01 slots and every other old region as a
        # deliberately conservative storage test for a future immutable ABI.
        removed=[r for r in layout['regions'] if r['name'].startswith('direct_records_')]
        assert len(removed)==len(packed['segments']) and sum(r['bytes'] for r in removed)==sum(s['bytes'] for s in packed['segments'])
        kept=[r for r in layout['regions'] if r not in removed];free=holes(kept)
        # Reserve64 bytes for a future <=6 segment descriptor. Choose it in
        # the smallest suitable gap before allocating row runs in large gaps.
        choices=[(hi-lo,lo) for lo,hi in free if hi-lo>=64];assert choices
        _,directory=min(choices);regions=kept+[dict(name='review_immutable_descriptor',address=directory,bytes=64)]
        remaining=len(records);first=0;segments=[];image=bytearray(raw)
        for lo,hi in sorted(holes(regions),key=lambda s:(-(s[1]-s[0]),s[0])):
            count=min(remaining,(hi-lo)//22)
            if not count:continue
            assert lo//65536==(lo+count*22-1)//65536
            data=b''.join(records[first:first+count]);image[lo:lo+len(data)]=data
            segments.append(dict(first_ID=first,rows=count,address=lo,bytes=len(data)));regions.append(dict(name='review_immutable_rows_'+str(len(segments)),address=lo,bytes=len(data)))
            first+=count;remaining-=count
            if not remaining:break
        feasible=remaining==0 and len(segments)<=6;all_bank_fit&=feasible;assert feasible,(match,remaining,segments)
        # Independent fixed-stride address mapping must recover every original
        # normal/tired/source ID, including 21-byte packet segment overlaps.
        for i,expected in enumerate(records):
            s=next(s for s in segments if s['first_ID']<=i<s['first_ID']+s['rows']);at=s['address']+(i-s['first_ID'])*22
            assert at//65536==(at+21)//65536 and bytes(image[at:at+22])==expected
            record_digest.update(bytes((match,))+struct.pack('<H',i)+expected)
        for r in kept:assert image[r['address']:r['address']+r['bytes']]==raw[r['address']:r['address']+r['bytes']],(match,r['name'])
        spans=sorted((r['address'],r['address']+r['bytes']) for r in regions);assert all(a[1]<=b[0] for a,b in zip(spans,spans[1:]))
        free_bytes=131072-sum(r['bytes'] for r in regions)
        profiles.append(dict(match=match,records=len(records),current_free_bytes=layout['free_bytes'],compressed_physical_bytes=sum(r['bytes'] for r in removed),expanded_bytes=22*len(records),descriptor_bytes=64,free_after_replacement=free_bytes,segments=segments,all_records_byte_exact=True,all_other_regions_unchanged=True,all_rows_single_bank=True,only_capacity_simulation=True))
        # Review an independent-row, byte-aligned metadata format. Keep the
        # existing lookup graph concept, with rewritten addresses/sizes; each
        # vector gets <=8 one-byte row offsets, avoiding whole-vector decode
        # for each selected fine row. This is NOT a runtime implementation.
        nr=layout['native_row_lookup'];stream=b''.join(raw[q['address']:q['address']+q['bytes']] for q in nr['segments']);meta=stream[20:]
        assert len(meta)==int.from_bytes(stream[8:10],'little')
        word=lambda i:int.from_bytes(meta[i:i+2],'little')
        classes=int.from_bytes(stream[6:8],'little');dictionary=int.from_bytes(stream[14:16],'little');keys=stream[18]
        structural=set(range(3*(classes+1)))|set(range(dictionary,dictionary+2*(keys+1)))
        for key in range(1,keys+1):
            at=word(dictionary+key*2);structural.update(range(at,at+1+meta[at]))
        vectors=set();exceptions=set()
        for root in range(classes+1):
            pointer=word(root*2)
            if pointer&32768:vectors.add(pointer&32767)
            elif pointer:
                at=pointer+1
                for _ in range(meta[pointer]):
                    first=meta[at];at+=1+2*(first==255);flags=meta[at];at+=1+bool(flags&1)+bool(flags&2)+bool(flags&4);vectors.add(word(at));at+=2
                    if flags&8:exceptions.add(word(at));at+=2
                structural.update(range(pointer,at))
        payloads=set()
        for pointer in vectors-{0,32767}:
            tag=meta[pointer];size=tag&63;mode=tag>>6;at=pointer+1
            if size==63:size=meta[at];at+=1
            valid=255
            if mode==2:at+=1
            elif mode==3:valid=meta[at];at+=2
            structural.update(range(pointer,at));payloads.add((at,size,valid.bit_count()))
        for pointer in exceptions-{0}:
            at=pointer+1;structural.add(pointer)
            for _ in range(meta[pointer]):
                _,_,mask,size=meta[at:at+4];structural.update(range(at,at+4));at+=4;payloads.add((at,size,mask.bit_count()));at+=size
        old_payload=set();new_payload_bytes=0;fixed_unique=set();decoded_rows=0
        for at,size,count in payloads:
            old_payload.update(range(at,at+size));rows=decode(meta[at:at+size],count);programs=[]
            for row in rows:
                spi=row['spi'];draws=row['draws'];normal,tired,sx,follows=spi if spi else (0,0,0,False);a,ax=draws[0] if draws else (0,0);b,bx=draws[1] if len(draws)>1 else (0,0)
                assert not spi or max(normal,tired)<len(records)
                flags=bool(spi)+bool(draws)*2+(len(draws)>1)*4+row['ko']*8+follows*16
                fixed_unique.add(struct.pack('<HHHH4B',normal,tired,a,b,ax,bx,sx,flags))
                encoded=bytearray((flags|(32 if spi and tired!=normal else 0),))
                if spi:
                    encoded+=struct.pack('<HB',normal,sx)
                    if tired!=normal:encoded+=struct.pack('<H',tired)
                for pc,x in draws:encoded+=struct.pack('<HB',pc,x)
                # Decode every proposed record independently and compare its
                # complete semantic row with the original predictive decoder.
                f=encoded[0];offset=1;ss=None;dd=[]
                if f&1:
                    nn,xx=struct.unpack_from('<HB',encoded,offset);offset+=3;tt=nn
                    if f&32:tt=struct.unpack_from('<H',encoded,offset)[0];offset+=2
                    ss=(nn,tt,xx,bool(f&16))
                for bit in (2,4):
                    if f&bit:dd.append(struct.unpack_from('<HB',encoded,offset));offset+=3
                assert offset==len(encoded) and dict(ko=bool(f&8),draws=dd,spi=ss)==row
                programs.append(bytes(encoded));decoded_rows+=1
            payload=bytearray(count);offset=count
            for i,program in enumerate(programs):payload[i]=offset;offset+=len(program)
            payload+=b''.join(programs);assert len(payload)==offset<=104
            for i,program in enumerate(programs):assert payload[payload[i]:payload[i]+len(program)]==program
            new_payload_bytes+=len(payload)
        assert not old_payload&structural,(match,'cannot safely reclaim shared metadata bytes')
        growth=new_payload_bytes-len(old_payload)+len(payloads) # conservative one extra header byte per payload
        metadata_bytes=len(stream)+growth
        removable=[r for r in layout['regions'] if r['name'].startswith(('direct_records_','native_row_lookup_')) or r['name'] in ('native_expanded_sources','native_expanded_sources_back','native_source_tags','native_source_tags_back')]
        old_cache=sum(r['bytes'] for r in removable if r['name'] in ('native_expanded_sources','native_expanded_sources_back','native_source_tags','native_source_tags_back'));assert old_cache==6912
        kept_fast=[r for r in layout['regions'] if r not in removable]
        dirs=sorted((hi-lo,lo) for lo,hi in holes(kept_fast) if hi-lo>=64);_,dir_at=dirs[0]
        regions_fast=kept_fast+[dict(name='review_fast_directory',address=dir_at,bytes=64)]
        # Prefer one bank-contained metadata extent, then fit source rows.
        options=[(hi-lo,lo) for lo,hi in holes(regions_fast) if hi-lo>=metadata_bytes];assert options,(match,'metadata fragmentation')
        _,meta_at=min(options);regions_fast.append(dict(name='review_independent_metadata',address=meta_at,bytes=metadata_bytes))
        left=len(records);row_segments=[]
        for lo,hi in sorted(holes(regions_fast),key=lambda q:-(q[1]-q[0])):
            count=min(left,(hi-lo)//22)
            if not count:continue
            row_segments.append(dict(address=lo,rows=count,bytes=count*22));regions_fast.append(dict(name='review_fast_rows_'+str(len(row_segments)),address=lo,bytes=count*22));left-=count
            if not left:break
        assert not left and 16+7*(1+len(row_segments))<=64
        spans=sorted((r['address'],r['address']+r['bytes']) for r in regions_fast);assert all(a[1]<=b[0] for a,b in zip(spans,spans[1:]))
        free_fast=131072-sum(r['bytes'] for r in regions_fast)
        naive_bytes=12*len(fixed_unique)+2*decoded_rows+6*len(payloads)
        metadata_profiles.append(dict(match=match,old_metadata_bytes=len(stream),predictive_payload_bytes=len(old_payload),independent_payload_and_row_offset_bytes=new_payload_bytes,payloads=len(payloads),decoded_rows=decoded_rows,metadata_growth_upper_bound=growth,new_metadata_bytes_upper_bound=metadata_bytes,metadata_address=meta_at,source_segments=row_segments,free_after_rows_and_metadata=free_fast,all_programs_semantically_exact=True,bank_contained_all_regions=True,naive_fixed_program_table_extra_bytes=naive_bytes,naive_fixed_table_balance=free_bytes+old_cache-naive_bytes,lookup_graph_rewriter_not_implemented=True,runtime_decoder_not_implemented=True))
        print('REVIEW immutable rows',match,len(records),'free',free_bytes,'segments',len(segments),flush=True)
    for p in (Path(__file__),ROOT/'tools/build_native_packed_layout.py',ROOT/'tools/pack_native_packet_rows.py',ROOT/'tools/native_row_predict.py',ROOT/'docs/native_direct_hybrid.md',ROOT/'src/PunchOutNativeRowPredict.c',ROOT/'src/PunchOutNativeRowLookup.c'):bind(p)
    core_costs=[dict(compiler=c['compiler'],updates=c['ROM_matching_updates'],total_clocks=c['frame_clocks_new'],mean_clocks=c['frame_clocks_new']/c['ROM_matching_updates'],worst_case_not_established_here=True) for c in core['core_comparisons']]
    result=dict(passed=True,audit_only=True,new_runtime_implementation=False,new_executable_image_emitted=False,ship_eligible=False,goal_complete=False,cpu_hz=cpu,nominal_field_clocks=nominal,synthetic_raster_clocks=raster,optimistic_preparation_window=optimistic,window_excludes_game_outer_IRQ_and_other_integration=True,current_miss_path_proven_too_slow=True,all64_miss_serial_floors_already_exceed_window=True,measured_fields=measured,hit_min=min(c['preparation_clocks'] for c in hits),hit_max=max(c['preparation_clocks'] for c in hits),miss_min=min(c['preparation_clocks'] for c in misses),miss_max=max(c['preparation_clocks'] for c in misses),source_repeat_sample_fields=repeat['fields'],alternating_repeat_potential=repeat['alternating_buffer_input_hits']/repeat['fields'],consecutive_repeat_potential=repeat['consecutive_input_repeats']/repeat['fields'],repeat_potential_not_whole_bout_deadline_proof=True,logic_subset_costs=core_costs,renderer_component_flash=64848,component_flash_remaining=65536-64848,complete_application_flash_fit_unproven=True,immutable_catalog_capacity_feasible_all14=all_bank_fit,immutable_catalog_total_records=sum(p['records'] for p in profiles),immutable_catalog_min_free=min(p['free_after_replacement'] for p in profiles),immutable_catalog_max_segments=max(len(p['segments']) for p in profiles),immutable_catalog_digest=record_digest.hexdigest(),immutable_catalog_profiles=profiles,immutable_backend_timing_not_measured=True,independent_metadata_profiles=metadata_profiles,rows_and_independent_metadata_capacity_feasible_all14=True,rows_and_independent_metadata_min_free=min(p['free_after_rows_and_metadata'] for p in metadata_profiles),independent_metadata_encoding_semantics_verified=True,lookup_graph_rewriter_implemented=False,metadata_lookup_and_command_costs_still_require_redesign=True,universal_hardware_impossibility_proven=False,source_bindings=bindings)
    (ROOT/'build/native-realtime-feasibility-v109.json').write_text(json.dumps(result,indent=2)+'\n')
    print('REVIEW PASS current miss path FAILS time; permanent exact rows FIT all14; runtime/deadline/full game still UNPROVEN',flush=True)
if __name__=='__main__':main()
