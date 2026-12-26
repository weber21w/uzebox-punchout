"""Check the linked compact blender against native blending and a pixel model."""
import argparse
import hashlib
import json
from pathlib import Path
import random

from pose_avr_test_cpu import load,run
from probe_128k_handoff_prep import pose_pixels
from probe_128k_live_crowd import cases as crowd_cases
from probe_128k_round_buffers import resource,ROOT


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build',type=Path)
    args=parser.parse_args()
    elf=args.build/'Playable.elf'
    program,symbols=load(elf)
    rng=random.Random(0xb1e4d)
    cases=0

    def check(data,odd,background=None):
        nonlocal cases
        count=len(data)
        src,dst=0x6f9,0x8f7
        mem=bytearray([165])*65536
        mem[src:src+count]=data
        if background is None:
            background=bytes(rng.randrange(256) for _ in range(count+odd))
        assert len(background)==count+odd
        mem[dst:dst+count+odd]=background
        wanted=bytearray(mem)
        for pixel in range(count*2):
            value=(data[pixel//2]>>(0 if pixel&1 else 4))&15
            if value:
                at=dst+(pixel+odd)//2
                shift=0 if (pixel+odd)&1 else 4
                wanted[at]=(wanted[at]&~(15<<shift))|(value<<shift)
        cycles=[]
        for name in ('CrowdBlend','CompactCrowdBlend'):
            actual=bytearray(mem)
            _,elapsed,_,writes,reads=run(program,symbols[name],actual,dst&255,0,0,0,
                registers={25:dst>>8,22:src&255,23:src>>8,20:count,18:odd})
            assert actual==wanted,(name,count,odd,data)
            assert all(dst<=at<dst+count+odd for at in writes)
            assert all(src<=at<src+count or dst<=at<dst+count+odd for at in reads)
            if not count:assert not reads and not writes
            if name=='CompactCrowdBlend' and not any(data):assert not writes
            if name=='CompactCrowdBlend' and not odd and all((v&240) and (v&15) for v in data):
                assert all(src<=at<src+count for at in reads)
            cycles.append(elapsed)
        cases+=1
        return cycles

    for value in range(256):
        for background in range(16):
            for odd in (0,1):
                check(bytes([value]),odd,bytes([background*17])*(1+odd))
    patterns={}
    for count in (0,2,3,5,19,32,48,254,255):
        for odd in (0,1):
            for kind in range(8):
                data=bytes(rng.randrange(256) for _ in range(count)) if kind>=4 else bytes([0,255,15,240][kind] for _ in range(count))
                elapsed=check(data,odd)
                if count==32 and kind<4:
                    patterns[f'{kind}:{odd}']=dict(native=elapsed[0],compact=elapsed[1])

    cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    fight,crowd=resource(cartridge,11),resource(cartridge,107)
    height=fight[12]
    totals=[0,0]
    fixture_rows=zero_bytes=total_bytes=0
    fixture_alignments=[0,0]
    for pose,top,x in crowd_cases(21):
        sprite=pose_pixels(fight,pose)
        first,last=crowd[64+pose*2:66+pose*2]
        for row in range(32):
            y=row+48-top
            if first<=y<last:
                data=sprite[y*32:y*32+32]
                origin=sprite[height*32+y]+24+x
                begin=(origin//3)*3
                odd=(origin-(begin&254))&1
                elapsed=check(data,odd)
                for i in (0,1):totals[i]+=elapsed[i]
                zero_bytes+=data.count(0)
                total_bytes+=len(data)
                fixture_alignments[odd]+=1
                fixture_rows+=1
    assert totals[1]<totals[0]
    report=dict(passed=True,cases=cases,all_source_bytes_and_background_nibbles=True,
        source_and_destination_page_crossings=True,output_and_read_guards=True,
        transparent_bytes_not_written=True,avr_abi_preserved=True,
        opaque_aligned_bytes_avoid_background_reads=True,
        fixture_rows=fixture_rows,fixture_alignments=fixture_alignments,
        fixture_zero_bytes=zero_bytes,fixture_total_bytes=total_bytes,
        fixture_native_cycles=totals[0],fixture_compact_cycles=totals[1],
        fixture_cycles_reduction_percent=100*(totals[0]-totals[1])/totals[0],
        patterns_32_bytes=patterns,
        linked_elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest())
    (args.build/'compact-blend-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':main()
