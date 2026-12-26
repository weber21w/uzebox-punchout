#!/usr/bin/env python3
"""Reserve per-buffer completed-field identities and source-tag leases in128KiB."""
import argparse,hashlib,json,struct
from pathlib import Path
from build_native_packed_layout import holes
from allocate_native_row_memo import crc16
ROOT=Path(__file__).resolve().parents[1]
DIRECTORY=130464;SLOT=832;BYTES=2*SLOT

def directory(match,address):
    raw=bytearray(b'CF01'+bytes((match,2,1,0))+address.to_bytes(3,'little')+struct.pack('<HHB',BYTES,SLOT,1))
    raw+=bytes(b^255 for b in raw[8:11])+struct.pack('<H',BYTES^65535)
    return bytes(raw+struct.pack('<H',crc16(raw))+b'\0')

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or h==digest,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    source=ROOT/'build/native-referee-ready-allocated-v75';prior=json.loads(bind(source/'validation.json'));assert prior['passed']
    for path,h in prior['source_bindings'].items():bind(path,h)
    cases=[]
    for match in range(14):
        layout=json.loads(bind(source/f'fight-{match:02}.json'));old=bind(source/f'fight-{match:02}.bin',layout['sha256']);assert len(old)==131072
        original=list(layout['regions']);assert any(lo<=DIRECTORY and DIRECTORY+24<=hi for lo,hi in holes(original))
        layout['regions'].append(dict(name='native_field_reuse_directory',address=DIRECTORY,bytes=24))
        options=[(hi-((lo+15)&~15),(lo+15)&~15) for lo,hi in holes(layout['regions']) if ((lo+15)&~15)+BYTES<=hi]
        assert options;_,at=min(options);assert at//65536==(at+BYTES-1)//65536
        layout['regions'].append(dict(name='native_field_reuse',address=at,bytes=BYTES))
        image=bytearray(old);image[DIRECTORY:DIRECTORY+24]=directory(match,at)
        for slot in (at,at+SLOT):
            raw=bytearray(SLOT);raw[:4]=b'CF01';raw[512:800]=b'\xff'*288;struct.pack_into('<H',raw,800,(288*255)&65535);image[slot:slot+SLOT]=raw
        allowed=set(range(DIRECTORY,DIRECTORY+24))|set(range(at,at+BYTES))
        assert all(a==b or i in allowed for i,(a,b) in enumerate(zip(old,image)))
        for r in original:assert image[r['address']:r['address']+r['bytes']]==old[r['address']:r['address']+r['bytes']]
        regions=sorted(layout['regions'],key=lambda r:r['address']);assert all(a['address']+a['bytes']<=b['address'] for a,b in zip(regions,regions[1:]))
        used=sum(r['bytes'] for r in regions);assert used==layout['used_bytes']+BYTES+24
        layout.update(used_bytes=used,free_bytes=131072-used,sha256=hashlib.sha256(image).hexdigest())
        layout['native_field_reuse']=dict(format='CF01',directory=DIRECTORY,address=at,bytes=BYTES,slots=2,slot_bytes=SLOT,ready_offset=4,cfg_offset=5,cfg_bytes=32,OAM_offset=37,shadow_offset=293,field_offset=506,tags_offset=512,initially_invalid=True)
        for suffix,raw in (('bin',bytes(image)),('json',(json.dumps(layout,indent=2)+'\n').encode())):
            path=out/f'fight-{match:02}.{suffix}';path.write_bytes(raw);bind(path)
        cases.append(dict(match=match,address=at,bytes=BYTES,free_bytes=layout['free_bytes'],sha256=layout['sha256']))
    for path in (Path(__file__),ROOT/'tools/build_native_packed_layout.py',ROOT/'tools/allocate_native_row_memo.py'):bind(path)
    report=dict(passed=True,component_only=True,ship_eligible=False,production_selected=False,capacity=131072,profiles=14,new_allocated_bytes=BYTES+24,minimum_free_bytes=min(c['free_bytes'] for c in cases),all_previous_regions_bytes_and_addresses_unchanged=True,all_other_bytes_unchanged=True,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('ALLOCATED CF01',14,'images; new bytes',BYTES+24,'minfree',report['minimum_free_bytes'],flush=True)
if __name__=='__main__':main()
