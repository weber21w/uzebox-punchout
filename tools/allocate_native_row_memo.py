#!/usr/bin/env python3
"""Reserve transactional semantic-row memo storage in all real128KiB images."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from build_native_packed_layout import holes
ROOT=Path(__file__).resolve().parents[1]
DIRECTORY=130464
DIRECTORY_BYTES=24
HEADER_BYTES=512
ROW_BYTES=12
ROWS=144
MEMO_BYTES=HEADER_BYTES+ROW_BYTES*ROWS


def crc16(raw):
    crc=65535
    for byte in raw:
        crc^=byte<<8
        for _ in range(8):crc=((crc<<1)^0x1021)&65535 if crc&32768 else (crc<<1)&65535
    return crc


def directory(match,address):
    raw=bytearray(b'RM01'+bytes((match,ROWS,ROW_BYTES,0))+address.to_bytes(3,'little')+struct.pack('<HHB',MEMO_BYTES,HEADER_BYTES,1))
    raw+=bytes(x^255 for x in raw[8:11])+struct.pack('<H',MEMO_BYTES^65535)
    assert len(raw)==21
    raw+=struct.pack('<H',crc16(raw))+b'\0';assert len(raw)==DIRECTORY_BYTES
    return bytes(raw)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--layouts',type=Path,default=ROOT/'build/native-referee-ready-allocated-v75');p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or h==digest,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    prior=json.loads(bind(a.layouts/'validation.json'));assert prior['passed'] and prior['capacity']==131072 and prior['profiles']==14
    for path,h in prior['source_bindings'].items():bind(path,h)
    cases=[]
    for match in range(14):
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));old=bind(a.layouts/f'fight-{match:02}.bin',layout['sha256']);assert len(old)==131072
        original_regions=sorted(layout['regions'],key=lambda r:r['address']);assert all(x['address']+x['bytes']<=y['address'] for x,y in zip(original_regions,original_regions[1:]))
        assert any(lo<=DIRECTORY and DIRECTORY+DIRECTORY_BYTES<=hi for lo,hi in holes(original_regions))
        layout['regions'].append(dict(name='native_row_memo_directory',address=DIRECTORY,bytes=DIRECTORY_BYTES))
        options=[]
        for low,high in holes(layout['regions']):
            at=(low+15)&~15
            if at+MEMO_BYTES<=high:options.append((high-at,at))
        assert options,match
        _,at=min(options);assert at//65536==(at+MEMO_BYTES-1)//65536
        layout['regions'].append(dict(name='native_row_memo',address=at,bytes=MEMO_BYTES))
        image=bytearray(old);image[DIRECTORY:DIRECTORY+DIRECTORY_BYTES]=directory(match,at)
        header=bytearray(HEADER_BYTES);header[:4]=b'RM01';header[5]=match
        # Initial height0 and ready0 forbid reuse. Header checksum covers
        # configuration/generation plus OAM/shadow; ready is separate.
        struct.pack_into('<H',header,14,sum(header[5:14])+sum(header[16:483]))
        image[at:at+HEADER_BYTES]=header;image[at+HEADER_BYTES:at+MEMO_BYTES]=b'\xff'*(ROW_BYTES*ROWS)
        allowed=set(range(DIRECTORY,DIRECTORY+DIRECTORY_BYTES))|set(range(at,at+MEMO_BYTES))
        assert all(x==y or index in allowed for index,(x,y) in enumerate(zip(old,image)))
        for r in original_regions:assert image[r['address']:r['address']+r['bytes']]==old[r['address']:r['address']+r['bytes']],(match,r['name'])
        regions=sorted(layout['regions'],key=lambda r:r['address']);assert all(x['address']+x['bytes']<=y['address'] for x,y in zip(regions,regions[1:]))
        assert all(r['address']//65536==(r['address']+r['bytes']-1)//65536 for r in regions)
        assert len(image)==131072
        used=sum(r['bytes'] for r in regions);assert used==layout['used_bytes']+MEMO_BYTES+DIRECTORY_BYTES
        layout.update(used_bytes=used,free_bytes=131072-used,sha256=hashlib.sha256(image).hexdigest())
        layout['native_row_memo']=dict(format='RM01',directory=DIRECTORY,directory_bytes=DIRECTORY_BYTES,address=at,bytes=MEMO_BYTES,
            header_bytes=HEADER_BYTES,rows=ROWS,row_bytes=ROW_BYTES,valid=at+4,OAM=at+16,shadow=at+272,
            config=at+5,config_bytes=7,generation=at+12,header_checksum=at+14,record_checksum='xor11_with_Y_and_A7',initially_invalid=True)
        for suffix,raw in (('bin',bytes(image)),('json',(json.dumps(layout,indent=2)+'\n').encode())):
            path=a.output/f'fight-{match:02}.{suffix}';path.write_bytes(raw);bind(path)
        cases.append(dict(match=match,address=at,bytes=MEMO_BYTES,directory=DIRECTORY,sha256=layout['sha256'],free_bytes=layout['free_bytes']))
        print('ALLOCATED RM01',match,at,MEMO_BYTES,'free',layout['free_bytes'],flush=True)
    for path in (Path(__file__),ROOT/'tools/build_native_packed_layout.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,runtime_integrated=False,production_selected=False,
        profiles=14,capacity=131072,new_allocated_bytes=MEMO_BYTES+DIRECTORY_BYTES,all_previous_regions_bytes_and_addresses_unchanged=True,
        all_other_bytes_unchanged=True,all_regions_nonoverlapping_and_single_bank=True,all_memos_initially_invalid=True,
        minimum_free_bytes=min(c['free_bytes'] for c in cases),cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':main()
