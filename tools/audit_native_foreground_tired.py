#!/usr/bin/env python3
"""Audit every FG64 source ID for accidental Mac-black palette aliases.

Build-only alternatives retain exact opponent RGB in both normal/tired modes.
No image, pool, vector, graphics, runtime or release is modified here.
"""
import hashlib,json,struct
from pathlib import Path
from pack_native_packet_rows import restore,span

ROOT=Path(__file__).resolve().parents[1]


def main():
    out=ROOT/'build/native-foreground-tired-audit-v71';out.mkdir(exist_ok=True,parents=True);bindings={}
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or expected==h,path
        bindings[str(path.resolve())]=h;return raw
    root=ROOT/'build/native-foreground-cache-allocated-v67'
    allocation=json.loads(bind(root/'validation.json'));assert allocation['passed']
    for path,h in allocation['source_bindings'].items():bind(Path(path),h)
    cases=[];alternatives=[]
    for match in range(14):
        image=bind(root/f'fight-{match:02}.bin');layout=json.loads(bind(root/f'fight-{match:02}.json'))
        packet=bytearray(layout['packed_records']['bytes'])
        for s in layout['packed_records']['segments']:packet[s['logical']:s['logical']+s['bytes']]=image[s['address']:s['address']+s['bytes']]
        records=[restore(packet,i) for i in range(layout['packed_records']['records'])]
        normal=image[31744:32512];tired=bytearray(normal);blue=image[32816]
        patch=next(r for r in layout['regions'] if r['name']=='tired_palette_patch');at=patch['address']
        bad={struct.unpack_from('<H',image,at+2+i*2)[0] for i in range(struct.unpack_from('<H',image,at)[0])}
        for i in bad:assert normal[i]==0;tired[i]=134
        def decode(record,rgb):
            return bytes(rgb[ch*256+code] for code in record[:21] for ch in range(3))+bytes((record[21]^blue,))
        def strip(row):
            start=next((i for i,v in enumerate(row) if v!=blue),64)
            end=next((i+1 for i in range(63,-1,-1) if row[i]!=blue),start)
            return row[start:end],start
        stable={};codes={}
        for code in range(256):
            if code not in (240,241) and not any(ch*256+code in bad for ch in range(3)):
                codes.setdefault(bytes(normal[ch*256+code] for ch in range(3)),code)
        for rid,record in enumerate(records):
            a,b=decode(record,normal),decode(record,tired)
            if a==b:
                shape,pad=strip(a);stable.setdefault(shape,[]).append((rid,pad))
        fg=layout['foreground_index'];raw=image[fg['address']:fg['address']+fg['bytes']]
        begin=struct.unpack_from('<H',raw,14)[0]
        ids={struct.unpack_from('<H',raw,at+1+y*3)[0] for at in range(begin,len(raw),25) for y in range(8) if raw[at]>>y&1}
        unsafe=aliases=synthesized=missing=0
        for rid in sorted(ids):
            pixels=decode(records[rid],normal)
            if pixels==decode(records[rid],tired):continue
            unsafe+=1;shape,old_pad=strip(pixels);candidate=stable.get(shape,[])
            item=dict(match=match,record=rid,normal_pixels_sha256=hashlib.sha256(pixels).hexdigest(),
                stable_existing_candidates=[dict(record=r,padding=p,source_X_delta=old_pad-p) for r,p in candidate])
            if candidate:aliases+=1
            else:
                possible=[]
                for pad in range(65-len(shape)):
                    canvas=bytes((blue,))*pad+shape+bytes((blue,))*(64-pad-len(shape))
                    groups=[canvas[i:i+3] for i in range(0,63,3)]
                    if not all(g in codes for g in groups):continue
                    encoded=bytes(codes[g] for g in groups)+bytes((canvas[-1]^blue,))
                    assert decode(encoded,normal)==decode(encoded,tired)==canvas
                    possible.append(((abs(pad-old_pad),len(span(encoded)[1]),encoded),pad,encoded))
                if possible:
                    _,pad,encoded=min(possible);synthesized+=1
                    item.update(synthesized_stable_record=encoded.hex(),source_X_delta=old_pad-pad)
                else:missing+=1
            alternatives.append(item)
        cases.append(dict(match=match,foreground_IDs=len(ids),unsafe_IDs=unsafe,existing_stable_aliases=aliases,
            synthesized_with_existing_stable_codes=synthesized,still_requires_codebook_work=missing,
            current_free_bytes=layout['free_bytes']))
        print('FG tired audit',cases[-1],flush=True)
    data=out/'alternatives.json';data.write_text(json.dumps(alternatives,indent=2)+'\n');bind(data)
    for path in (Path(__file__),ROOT/'tools/pack_native_packet_rows.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,audit_only=True,runtime_integrated=False,ship_eligible=False,profiles=14,
        all_FG64_vector_IDs_audited=True,normal_tired_stability_only=True,images_unchanged=True,
        unsafe_IDs=sum(c['unsafe_IDs'] for c in cases),existing_stable_aliases=sum(c['existing_stable_aliases'] for c in cases),
        synthesized_stable_records=sum(c['synthesized_with_existing_stable_codes'] for c in cases),
        still_requires_codebook_work=sum(c['still_requires_codebook_work'] for c in cases),
        alternatives_allocated=False,physical_X_and_final_allocation_verified=False,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
