#!/usr/bin/env python3
"""Measure lossless Mac descriptor packing with the existing triplet decoder.

Produces intermediate assets only. Linked AVR row addresses stay unchanged;
new links must repack their relocated pointers before using this format.
"""
import argparse,hashlib,json,struct
from pathlib import Path
from pose_codec import pack
from build_crowd_assets import descriptors
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',type=Path,default=ROOT/'build/128k-triplet-seeded/fight-00.bin')
    p.add_argument('--output',type=Path,default=ROOT/'build/native-mac-compression')
    a=p.parse_args();raw=a.image.read_bytes();count=137;plane_size=3738
    assert len(raw)==131072 and raw[32768:32772]==b'PFT3'
    pool=bytearray();directory=bytearray();streams={};cases=[]
    for pose in range(count):
        address,origin,height=struct.unpack_from('<HBB',raw,pose*4)
        assert 1<=height<=149
        planes=[raw[address+k*plane_size:address+k*plane_size+height] for k in range(3)]
        coded=b''.join(pack(bytes((v-(plane[i-1] if i else 0))&255 for i,v in enumerate(plane))) for plane in planes)
        assert len(coded)<=448
        expected=list(zip(*planes));assert descriptors(coded,height)==expected
        if coded not in streams:streams[coded]=len(pool);pool.extend(coded)
        offset=count*6+streams[coded];directory.extend(struct.pack('<HHBB',offset,len(coded),origin,height))
        cases.append(dict(pose=pose,height=height,bytes=len(coded),offset=offset))
    result=bytes(directory+pool)
    for c in cases:
        offset,size,origin,height=struct.unpack_from('<HHBB',result,c['pose']*6)
        old,old_origin,old_height=struct.unpack_from('<HBB',raw,c['pose']*4)
        assert (origin,height)==(old_origin,old_height)
        assert descriptors(result[offset:offset+size],height)==list(zip(*(raw[old+k*plane_size:old+k*plane_size+height] for k in range(3))))
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);(out/'mac-descriptors.bin').write_bytes(result)
    report=dict(passed=True,intermediate_only=True,runtime_integrated=False,poses=count,
        original_bytes=count*4+3*plane_size,bytes=len(result),saved_bytes=count*4+3*plane_size-len(result),
        unique_streams=len(streams),source_path=str(a.image.resolve()),source_sha256=hashlib.sha256(raw).hexdigest(),
        packed_sha256=hashlib.sha256(result).hexdigest(),row_addresses_preserved=True,descriptor_rows_exact=True,cases=cases)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='cases'},indent=2))
if __name__=='__main__':main()
