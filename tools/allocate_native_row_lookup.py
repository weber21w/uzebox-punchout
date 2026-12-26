#!/usr/bin/env python3
"""Allocate exact native lookup data using eight proven704-byte crowd slots.

Produces128K component images with a NEW PN44 ABI, not a runnable cartridge.
Runtime must consume its segment directory and use704-byte crowd slots. Old
1024-byte-slot code must never load these images. No pixel/audio record moves.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--layouts',type=Path,required=True)
    parser.add_argument('--lookup',type=Path,required=True)
    parser.add_argument('--crowd-bound',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True);bindings={}
    (args.output/'validation.json').write_text('{"passed":false}\n')
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    def report(path):
        result=json.loads(bind(path));assert result['passed']
        for source,digest in result['source_bindings'].items():
            assert hashlib.sha256(bind(Path(source))).hexdigest()==digest,('Stale source',source)
        return result
    layouts=report(args.layouts/'validation.json')
    metadata=report(args.lookup/'validation.json')
    bound=report(args.crowd_bound/'validation.json')
    assert bound['cache_entries_after']==8 and bound['slot_bytes_after']==704 and bound['maximum_packet_bytes']<=704
    assert metadata['format'] in ('NR44','NR45') and metadata['layout_version']==1
    stream_magic=metadata['format'].encode();image_magic=b'PN44' if stream_magic==b'NR44' else b'PN45'
    cases=[];checked=0
    for source_case in metadata['cases']:
        match=source_case['match'];image=bytearray(bind(args.layouts/f'fight-{match:02}.bin'))
        original=bytes(image);case=json.loads(bind(args.layouts/f'fight-{match:02}.json'))
        assert len(image)==131072 and hashlib.sha256(image).hexdigest()==case['sha256']
        stream=bind(args.lookup/f'lookup-{match:02}.bin')
        assert hashlib.sha256(stream).hexdigest()==source_case['sha256']
        crowd=next(r for r in case['regions'] if r['name']=='crowd_cache')
        assert crowd['bytes']==8192 and not any(image[crowd['address']:crowd['address']+8192]),'Existing seeds require explicit repacking'
        crowd['bytes']=5632
        intervals=sorted((r['address'],r['address']+r['bytes']) for r in case['regions'])
        assert all(a[1]<=b[0] for a,b in zip(intervals,intervals[1:]))
        holes=[];at=0
        for lo,hi in [*intervals,(131072,131072)]:
            if lo>at:
                for bank in (0,65536):
                    left,right=max(at,bank),min(lo,bank+65536)
                    if right>left:holes.append((left,right))
            at=hi
        segments=[];offset=0
        for lo,hi in sorted(holes,key=lambda v:(-(v[1]-v[0]),v[0])):
            size=min(len(stream)-offset,hi-lo)
            if not size:break
            image[lo:lo+size]=stream[offset:offset+size]
            segments.append(dict(logical=offset,address=lo,bytes=size));offset+=size
            case['regions'].append(dict(name=f'native_row_lookup_{len(segments)-1}',address=lo,bytes=size))
        assert offset==len(stream),('Lookup does not fit',match,offset,len(stream))
        # EXTRA0..397 retain all existing font/layout/inverse/palette pointers.
        # The native PN44 consumer must validate this directory before using
        # any crowd-cache address. Each segment is confined to one SPI bank.
        extra=case['fixed_addresses']['extra'];directory=extra+398
        raw=stream_magic+struct.pack('<HBH',704,len(segments),len(stream))
        for part in segments:
            raw+=part['address'].to_bytes(3,'little')+struct.pack('<H',part['bytes'])
        assert len(raw)<=114
        image[directory:directory+len(raw)]=raw
        image[32768:32772]=image_magic
        # Independently reconstruct through the persisted segment directory;
        # do not validate only the allocator's in-memory segment list.
        assert image[directory:directory+4]==stream_magic
        stride,count,size=struct.unpack_from('<HBH',image,directory+4)
        restored=bytearray();physical_parts=[]
        assert stride==704 and count==len(segments) and size==len(stream)
        for index in range(count):
            at=directory+9+index*5
            address=int.from_bytes(image[at:at+3],'little');size=struct.unpack_from('<H',image,at+3)[0]
            assert size and address//65536==(address+size-1)//65536 and address+size<=131072
            restored+=image[address:address+size];physical_parts.append((address,address+size))
        assert restored==stream
        allowed=set(range(32768,32772))|set(range(directory,directory+len(raw)))
        for lo,hi in physical_parts:allowed.update(range(lo,hi))
        assert all(a==b or i in allowed for i,(a,b) in enumerate(zip(original,image)))
        # Every retained old-owned byte except the explicit ABI/directory
        # fields is unchanged; the freed cache tail had no initial pixel data.
        for region in case['regions']:
            if region['name'].startswith('native_row_lookup_'):continue
            lo=region['address'];hi=lo+region['bytes']
            for i in range(lo,hi):
                if i not in allowed:assert image[i]==original[i];checked+=1
        case['used_bytes']=sum(r['bytes'] for r in case['regions'])
        case['free_bytes']=131072-case['used_bytes'];assert case['free_bytes']>=0
        case['sha256']=hashlib.sha256(image).hexdigest()
        case['image_ABI']=image_magic.decode();case['crowd_cache_slot_bytes']=704;case['crowd_cache_entries']=8
        case['native_row_lookup']=dict(directory=directory,directory_bytes=len(raw),segments=segments,
            stream_bytes=len(stream),stream_sha256=hashlib.sha256(stream).hexdigest(),format=stream_magic.decode(),layout_version=1)
        (args.output/f'fight-{match:02}.bin').write_bytes(image)
        (args.output/f'fight-{match:02}.json').write_text(json.dumps(case,indent=2)+'\n')
        rows=args.layouts/f'rows-{match:02}.json';(args.output/rows.name).write_bytes(bind(rows))
        cases.append(case)
        print('Allocated native lookup',match,len(stream),'bytes',len(segments),'segments; free',case['free_bytes'],flush=True)
    bind(Path(__file__))
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        image_ABI=image_magic.decode(),capacity=131072,images=len(cases),native_row_lookup_allocated=True,
        minimum_free_bytes=min(c['free_bytes'] for c in cases),crowd_cache_entries=8,crowd_slot_bytes=704,
        runtime_704_byte_slots_required=True,runtime_segment_reader_required=True,
        live_native_foreground_complete=False,round_two_three_initializers_allocated=False,
        whole_bout_pacing_verified=False,native_469_handoff_verified=False,
        previous_owned_bytes_checked=checked,pixel_record_addresses_unchanged=True,original_pixel_audio_bytes_unchanged=True,
        pose_deltas=True,pose_forest=True,cases=cases,source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
