#!/usr/bin/env python3
"""Measure expanded-row cache demand for every original opponent pose pair.

This is a necessary base-foreground capacity check, not a native composition,
cold preparation timing, ownership, or whole-game cache sufficiency proof.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from native_pose_forest import restore
from pack_native_packet_rows import restore as record

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or digest==actual,path
        bindings[str(path.resolve())]=actual;return raw
    source=json.loads(bind(a.layouts/'validation.json'));assert source['passed']
    for path,digest in source['source_bindings'].items():bind(Path(path),digest)
    cases=[]
    for c in source['cases']:
        match=c['match'];layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        image=bind(a.layouts/f'fight-{match:02}.bin',c['sha256'])
        parts=layout['packed_records']['segments'];packet=bytearray(layout['packed_records']['bytes'])
        for part in parts:packet[part['logical']:part['logical']+part['bytes']]=image[part['address']:part['address']+part['bytes']]
        magic,records,index,pool,end=struct.unpack_from('<4s4H',packet);assert magic==b'TR47' and end==len(packet)
        trimmed=set();full=set();blank=set()
        for rid in range(records):
            offset,code=struct.unpack_from('<HB',packet,12+rid*3)
            if code==253:blank.add(rid);assert record(packet,rid)==bytes(22)
            elif code==21:
                full.add(rid);logical=pool+offset
                # A direct full-width read must be covered by one physical
                # segment and stay inside its 64 KiB SPI bank.
                locations=[part['address']+logical-part['logical'] for part in parts
                    if part['logical']<=logical and logical+22<=part['logical']+part['bytes']]
                assert any((at&65535)+22<=65536 and image[at:at+22]==record(packet,rid) for at in locations)
            else:trimmed.add(rid)
        count,height=struct.unpack_from('<HB',image,32778);base=struct.unpack_from('<I',image,32800)[0]
        programs=[]
        for pose in range(count):
            offset,token=struct.unpack_from('<HH',image,33088+pose*4);parent=token>>9
            programs.append(dict(parent=parent-1 if parent else None,program=image[base+offset:base+offset+(token&511)]))
        commands=restore(programs,height);sets=[]
        for raw in commands:
            ids={struct.unpack_from('<H',raw,at)[0] for at in range(0,len(raw),3)};assert max(ids)<records
            sets.append(ids&trimmed)
        maximum_single=max(map(len,sets));maximum_union=0;pair=None
        for first,left in enumerate(sets):
            for second,right in enumerate(sets):
                n=len(left|right)
                if n>maximum_union:maximum_union=n;pair=(first,second)
        value=dict(match=match,opponent_poses=count,pose_pairs=count*count,records=records,
            trimmed_records=len(trimmed),direct_full_records=len(full),shared_blank_records=len(blank),
            maximum_single_pose_trimmed_rows=maximum_single,maximum_pose_pair_trimmed_rows=maximum_union,
            maximum_pair=pair,expanded_pixels_and_u16_tags_bytes=maximum_union*24,
            free_bytes=layout['free_bytes'],native_Mac_foreground_extras_included=False)
        cases.append(value);print('BASE POSE CACHE',match,maximum_single,'single;',maximum_union,'union; free',layout['free_bytes'],flush=True)
    for path in (Path(__file__),ROOT/'tools/native_pose_forest.py',ROOT/'tools/pack_native_packet_rows.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        base_opponent_poses_only=True,native_composition_capacity_proven=False,cache_implemented=False,
        preparation_deadline_verified=False,IRQ_main_ownership_verified=False,
        cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
