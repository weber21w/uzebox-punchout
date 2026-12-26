#!/usr/bin/env python3
"""Allocate normal/tired-stable FG64 sources without changing old records.

Keep exact 64-pixel padding and every old TR47 ID. Only foreground vector
IDs change; no origin, palette, ROM, audio or NR52 operand is approximated.
Overlapping21-byte packet segments keep every22-byte literal directly readable.
These are component images, not a production renderer or release cartridge.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from build_native_packed_layout import holes
from pack_native_packet_rows import restore,span

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,default=ROOT/'build/native-foreground-cache-allocated-v67')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=True,parents=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or expected==h,path
        assert bindings.get(str(path.resolve()),h)==h,path;bindings[str(path.resolve())]=h;return raw
    previous=json.loads(bind(a.layouts/'validation.json'));assert previous['passed']
    for path,h in previous['source_bindings'].items():bind(Path(path),h)
    assert previous['source_pair']=='DP66' and previous['foreground_index']=='FG64'
    cases=[]
    for match in range(14):
        original=bind(a.layouts/f'fight-{match:02}.bin');image=bytearray(original)
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));assert hashlib.sha256(original).hexdigest()==layout['sha256']
        info=layout['packed_records'];packet=bytearray(info['bytes'])
        for s in info['segments']:packet[s['logical']:s['logical']+s['bytes']]=original[s['address']:s['address']+s['bytes']]
        old_count=info['records'];records=[restore(packet,i) for i in range(old_count)]
        rgb=original[31744:32512];tired=bytearray(rgb);blue=original[32816]
        patch=next(r for r in layout['regions'] if r['name']=='tired_palette_patch');at=patch['address']
        bad={struct.unpack_from('<H',original,at+2+i*2)[0] for i in range(struct.unpack_from('<H',original,at)[0])}
        for i in bad:assert rgb[i]==0;tired[i]=134
        def decode(record,palette):
            return bytes(palette[ch*256+code] for code in record[:21] for ch in range(3))+bytes((record[21]^blue,))
        stable_codes={};stable_rows={}
        for code in range(256):
            if code not in (240,241) and not any(ch*256+code in bad for ch in range(3)):
                stable_codes.setdefault(bytes(rgb[ch*256+code] for ch in range(3)),code)
        for rid,record in enumerate(records):
            pixels=decode(record,rgb)
            if pixels==decode(record,tired):stable_rows.setdefault(pixels,rid)
        fg=layout['foreground_index'];fg_at=fg['address'];index=bytearray(original[fg_at:fg_at+fg['bytes']])
        vector_at=struct.unpack_from('<H',index,14)[0];old_index=bytes(index)
        ids={struct.unpack_from('<H',index,at+1+y*3)[0] for at in range(vector_at,len(index),25) for y in range(8) if index[at]>>y&1}
        mapping={};appended=[]
        for rid in sorted(ids):
            pixels=decode(records[rid],rgb)
            if pixels==decode(records[rid],tired):continue
            target=stable_rows.get(pixels)
            if target is None:
                groups=[pixels[i:i+3] for i in range(0,63,3)]
                assert all(g in stable_codes for g in groups),(match,rid,'No same-padding stable encoding')
                record=bytes(stable_codes[g] for g in groups)+bytes((pixels[-1]^blue,))
                assert decode(record,rgb)==decode(record,tired)==pixels
                target=len(records);records.append(record);stable_rows[pixels]=target
                appended.append(dict(old_record=rid,new_record=target,encoded=record.hex()))
            mapping[rid]=target
        changed_vectors=0
        for at in range(vector_at,len(index),25):
            for y in range(8):
                if not(index[at]>>y&1):continue
                off=at+1+y*3;rid=struct.unpack_from('<H',index,off)[0]
                if rid in mapping:struct.pack_into('<H',index,off,mapping[rid]);changed_vectors+=1
        count=len(records);assert count<32768
        index[5]=(count-1).bit_length();struct.pack_into('<H',index,18,count)
        # Every origin and acceptance domain stays byte-identical. Whole
        # decoded RGB rows (including exact padding) match in both modes.
        for at in range(vector_at,len(index),25):
            assert index[at]==old_index[at]
            for y in range(8):
                off=at+1+y*3;assert index[off+2]==old_index[off+2]
                if not(index[at]>>y&1):continue
                before=struct.unpack_from('<H',old_index,off)[0];after=struct.unpack_from('<H',index,off)[0]
                assert decode(records[before],rgb)==decode(records[after],rgb)==decode(records[after],tired)
        new_packet=bytes(packet)
        if appended:
            old_pool_at=12+old_count*3;pool=bytearray(packet[old_pool_at:]);directory=bytearray(packet[12:old_pool_at])
            for record in records[old_count:]:
                prefix,literal=span(record);offset=pool.find(literal) if literal else 0
                if offset<0:
                    overlap=next((n for n in range(min(21,len(literal),len(pool)),0,-1) if pool[-n:]==literal[:n]),0)
                    offset=len(pool)-overlap;pool.extend(literal[overlap:])
                code=253 if not literal else prefix*(45-prefix)//2+len(literal)-1
                directory+=struct.pack('<HB',offset,code)
            size=12+len(directory)+len(pool);assert size<65536
            new_packet=struct.pack('<4s4H',b'TR47',count,12,12+count*3,size)+directory+pool
            assert pool[:len(packet)-old_pool_at]==packet[old_pool_at:]
        assert all(restore(new_packet,i)==r for i,r in enumerate(records))
        old_regions=list(layout['regions']);removed=[]
        if appended:
            removed=[r for r in old_regions if r['name'].startswith('direct_records_')]
            assert sum(r['bytes'] for r in removed)==sum(s['bytes'] for s in info['segments'])
            layout['regions']=[r for r in old_regions if r not in removed]
            available=sorted(holes(layout['regions']),key=lambda h:(-(h[1]-h[0]),h[0]))
            segments=[];end=0
            for lo,hi in available:
                begin=end-21 if segments else 0;n=min(hi-lo,len(new_packet)-begin)
                if n<22:continue
                assert len(segments)<5,(match,'Packet needs more than five segments')
                image[lo:lo+n]=new_packet[begin:begin+n]
                segments.append(dict(logical=begin,address=lo,bytes=n))
                layout['regions'].append(dict(name=f'direct_records_{len(segments)-1}',address=lo,bytes=n))
                end=begin+n
                if end==len(new_packet):break
            assert end==len(new_packet),(match,'Packet allocation incomplete',end,len(new_packet))
            info.update(bytes=len(new_packet),records=count,segments=segments)
            extra=layout['fixed_addresses']['extra']
            raw=b'PT52'+struct.pack('<HBB',len(new_packet),len(segments),match)
            for s in segments:raw+=struct.pack('<H',s['logical'])+s['address'].to_bytes(3,'little')+struct.pack('<H',s['bytes'])
            assert len(raw)<=43;image[extra+437:extra+480]=raw.ljust(43,b'\0')
        extra=layout['fixed_addresses']['extra']
        struct.pack_into('<H',image,extra+26,count);image[fg_at:fg_at+len(index)]=index
        image[extra+86]=0  # FC67 cannot bless an old source-ID table.
        reconstructed=bytearray(len(new_packet))
        for s in info['segments']:
            data=image[s['address']:s['address']+s['bytes']]
            assert data==new_packet[s['logical']:s['logical']+s['bytes']]
            reconstructed[s['logical']:s['logical']+s['bytes']]=data
        assert bytes(reconstructed)==new_packet
        # Every literal and descriptor remains directly readable inside one
        # bank-contained segment; 21 duplicate bytes bridge all boundaries.
        for rid in range(count):
            offset,code=struct.unpack_from('<HB',new_packet,12+rid*3);prefix,length=22,0
            if code!=253:
                prefix=0;n=22
                while code>=n:code-=n;n-=1;prefix+=1
                length=code+1
            if length:
                logical=12+count*3+offset
                assert any(s['logical']<=logical and logical+length<=s['logical']+s['bytes'] for s in info['segments'])
            assert restore(reconstructed,rid)==records[rid]
        allowed=set(range(fg_at,fg_at+len(index)))|set(range(extra+26,extra+28))|set(range(extra+437,extra+480))|{extra+86}
        for r in [*removed,*[r for r in layout['regions'] if r not in old_regions]]:allowed.update(range(r['address'],r['address']+r['bytes']))
        assert all(a==b or i in allowed for i,(a,b) in enumerate(zip(original,image)))
        for r in old_regions:
            if r not in removed and r['name'] not in ('extra','native_foreground_index'):
                at,n=r['address'],r['bytes'];assert image[at:at+n]==original[at:at+n],(match,r['name'])
        ordered=sorted(layout['regions'],key=lambda r:r['address'])
        assert all(a['address']+a['bytes']<=b['address'] for a,b in zip(ordered,ordered[1:]))
        assert all(0<=r['address']<r['address']+r['bytes']<=131072 for r in ordered)
        assert all(r['address']//65536==(r['address']+r['bytes']-1)//65536 for r in ordered)
        layout['used_bytes']=sum(r['bytes'] for r in ordered);layout['free_bytes']=131072-layout['used_bytes']
        assert layout['free_bytes']>=0
        layout['sha256']=hashlib.sha256(image).hexdigest()
        layout['foreground_stability']=dict(normal_and_tired=True,old_record_IDs_retained=old_count,
            replaced_FG_IDs=len(mapping),new_records=len(appended),source_X_delta=0)
        for name,data in ((f'fight-{match:02}.bin',image),(f'fight-{match:02}.json',(json.dumps(layout,indent=2)+'\n').encode()),
            (f'packets-{match:02}.bin',new_packet),(f'mapping-{match:02}.json',(json.dumps(dict(mapping=mapping,appended=appended),indent=2)+'\n').encode())):
            (out/name).write_bytes(data);bind(out/name)
        item=dict(match=match,old_records=old_count,records=count,unsafe_FG_IDs=len(mapping),new_records=len(appended),
            vector_rows_changed=changed_vectors,old_packet_bytes=len(packet),packet_bytes=len(new_packet),
            segments=len(info['segments']),free_bytes=layout['free_bytes'],sha256=layout['sha256'])
        cases.append(item);print('PASS stable FG allocation',item,flush=True)
    for path in (Path(__file__),ROOT/'tools/build_native_packed_layout.py',ROOT/'tools/pack_native_packet_rows.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,production_selected=False,
        source_cache='SC57',source_pair='DP66',foreground_index='FG64',foreground_cache='FC67',profiles=14,capacity=131072,
        all_old_source_IDs_and_decoded_bytes_retained=True,NR52_ROM_audio_palettes_unchanged=True,
        foreground_normal_tired_pixels_identical=True,source_origins_and_acceptance_domains_unchanged=True,
        packet_literals_directly_readable=True,overlap_bytes=21,maximum_segments=max(c['segments'] for c in cases),
        new_records=sum(c['new_records'] for c in cases),replaced_FG_IDs=sum(c['unsafe_FG_IDs'] for c in cases),
        minimum_free_bytes=min(c['free_bytes'] for c in cases),cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
