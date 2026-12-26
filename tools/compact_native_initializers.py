#!/usr/bin/env python3
"""Drop zero runs from verified native core packets for a zeroing loader."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def decode(packet,size,require_full=False):
    result=bytearray(size);seen=set();at=0
    while True:
        assert at+3<=len(packet)
        offset=int.from_bytes(packet[at:at+2],'little');count=packet[at+2];at+=3
        if offset==65535:
            assert count==0 and at==len(packet);break
        assert count and offset+count<=size and at+count<=len(packet)
        result[offset:offset+count]=packet[at:at+count];at+=count
        seen.update(range(offset,offset+count))
    if require_full:assert len(seen)==size
    return result


def encode(core):
    # Optimal literal runs with a three-byte header, up to255 bytes per run.
    # Skip arbitrary zero bytes; the production native loader clears the core.
    n=len(core);cost=[0]*(n+1);choice=[None]*n
    for start in range(n-1,-1,-1):
        if not core[start]:cost[start]=cost[start+1];continue
        end=min(n,start+255)
        last=min((last for last in range(start+1,end+1) if core[last-1]),key=lambda last:3+last-start+cost[last])
        cost[start]=3+last-start+cost[last];choice[start]=last
    packet=bytearray();start=0
    while start<n:
        last=choice[start]
        if last is None:start+=1;continue
        packet+=start.to_bytes(2,'little')+bytes((last-start,))+core[start:last];start=last
    assert len(packet)==cost[0]
    return bytes(packet+b'\xff\xff\0')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    bindings={}
    def read(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    manifest=json.loads(read(a.source/'validation.json'));assert manifest['passed']
    export=read(a.source/'export.c');assert hashlib.sha256(export).hexdigest()==manifest['source_sha256']
    (out/'export.c').write_bytes(export)
    read(ROOT/'src/TripletCrowd.inc');read(Path(__file__))
    cases=[]
    for case in manifest['cases']:
        packet=read(a.source/f'init-{case["match"]:02}.bin');assert hashlib.sha256(packet).hexdigest()==case['sha256']
        core=decode(packet,manifest['core_bytes'],require_full=True)
        compact=encode(core);assert decode(compact,len(core))==core
        (out/f'init-{case["match"]:02}.bin').write_bytes(compact)
        cases.append(dict(case,bytes=len(compact),original_bytes=len(packet),saved_bytes=len(packet)-len(compact),
            sha256=hashlib.sha256(compact).hexdigest(),core_sha256=hashlib.sha256(core).hexdigest()))
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    result=dict(manifest,cases=cases,zero_fill_required=True,byte_exact_core_roundtrip=True,
        compact_tool_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),compact_source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(passed=True,cases=[{k:c[k] for k in ('match','bytes','saved_bytes')} for c in cases]),indent=2))


if __name__=='__main__':main()
