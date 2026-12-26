#!/usr/bin/env python3
"""Bound all eight crowd-cache slots without dropping cache entries or pixels.

For every existing opponent pose, use its actual allocated record phase and
opacity. Enumerate all three common X phases and every32-row vertical window.
Right-edge clipping can only reduce the unclipped payload bound. This is not
a bound for arbitrary new OAM artwork, nor a whole-bout CPU pacing test.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from probe_128k_round_buffers import resource
from probe_128k_handoff_prep import pose_pixels

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--layouts',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True);bindings={}
    (args.output/'validation.json').write_text('{"passed":false}\n')
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    manifest=json.loads(bind(args.layouts/'validation.json'));assert manifest['passed']
    cartridge=bind(ROOT/'default/PUNCHOUT.UZE');cases=[];row_checks=window_checks=0
    for match in range(14):
        fight=resource(cartridge,match);count,height=struct.unpack_from('<HB',fight,10)
        image=bind(args.layouts/f'fight-{match:02}.bin');case=json.loads(bind(args.layouts/f'fight-{match:02}.json'))
        assert hashlib.sha256(image).hexdigest()==case['sha256']
        rows=json.loads(bind(args.layouts/f'rows-{match:02}.json'))
        by_pixels={bytes.fromhex(row['semantic_pixels']):row for row in rows}
        tables=image[31744:32512];blue=fight[48];best=72;worst=None
        for pose in range(count):
            body=pose_pixels(fight,pose);origins=body[height*32:]
            physical=[]
            for y in range(height):
                rgb=bytes(fight[48+v] for code in body[y*32:y*32+32] for v in (code>>4,code&15))
                row=by_pixels[rgb];raw=image[row['normal']:row['normal']+22]
                pixels=bytes(tables[c*256+v] for v in raw[:21] for c in range(3))+bytes((raw[21]^blue,))
                canvas=bytearray([blue]*192);expected=bytearray(canvas)
                canvas[64-row['phase']:128-row['phase']]=pixels;expected[64:128]=rgb
                assert canvas==expected
                pairs=[pixels[i:i+2]!=bytes((blue,blue)) for i in range(0,64,2)]
                begin=next((i for i,v in enumerate(pairs) if v),32)
                end=next((i+1 for i in range(31,-1,-1) if pairs[i]),begin)
                physical.append((origins[y]-row['phase']+24+begin*2,end-begin))
                row_checks+=1
            for phase in range(3):
                costs=[]
                for left,n in physical:
                    x=left+phase
                    cost=(x+n*2+2)//3-x//3 if n else 0
                    assert 0<=cost<=23
                    costs.append(cost)
                # Covers every partial/full intersection with the32 crowd rows;
                # all more distant windows contain no opponent pixels.
                padded=[0]*31+costs+[0]*31
                running=sum(padded[:32])
                for first in range(len(padded)-31):
                    if first:running+=padded[first+31]-padded[first-1]
                    packet=72+running;window_checks+=1
                    if packet>best:
                        best=packet;worst=dict(pose=pose,x_mod3=phase,first_source_row=first-31)
        assert best<=704,(match,best)
        cases.append(dict(match=match,poses=count,height=height,maximum_packet_bytes=best,worst_case=worst,
                          cache_entries=8,proposed_slot_bytes=704,cache_bytes=5632,bytes_recovered=2560))
        print('Bounded crowd cache',match,'maximum',best,'<=704; all8 slots retained',flush=True)
    for path in (Path(__file__),ROOT/'tools/probe_128k_round_buffers.py',ROOT/'tools/probe_128k_handoff_prep.py',ROOT/'src/TripletCrowd.inc',ROOT/'src/TripletCrowdCache.h',ROOT/'src/TripletCrowdRow.s'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        all_existing_opponent_poses=True,all_three_common_X_phases=True,all_vertical_windows=True,
        right_edge_clipping_only_reduces_bound=True,legal_nonnegative_raster_X_required=True,
        palette_and_record_bytes_unchanged=True,arbitrary_new_native_OAM_artwork_verified=False,
        cache_entries_before=8,cache_entries_after=8,slot_bytes_before=1024,slot_bytes_after=704,
        cache_bytes_before=8192,cache_bytes_after=5632,bytes_recovered_per_image=2560,
        row_pixel_checks=row_checks,vertical_window_checks=window_checks,
        maximum_packet_bytes=max(c['maximum_packet_bytes'] for c in cases),
        whole_bout_pacing_verified=False,cache_policy_changed=False,cases=cases,source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
