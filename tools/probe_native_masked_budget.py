#!/usr/bin/env python3
"""Count the exact pixel-body slots for a full-width masked TR47 candidate.

A necessary CPU-slot test, not a new raster or gameplay proof. Keep the
existing 44 erases, KO strip, pixels, pending command byte and font handoff.
A conditional two-clock source mask cannot straddle a video write.
"""
import argparse
import hashlib
import inspect
import json
from pathlib import Path
import native_direct_masked as masked
from generate_triplet_pixels import resident_generate

ROOT=Path(__file__).resolve().parents[1]

def analyze(early_headers=False):
    # Inspect the same node graph used by the verified hybrid generator;
    # expose its graph locally without editing the source-bound baseline.
    source=inspect.getsource(masked.generate).replace('def generate(','def graph(',1)
    marker="    scope={'FIFO'"
    assert source.count(marker)==1
    source=source.replace(marker,"    source=source.replace('missing=[str(k)', 'debug_nodes=nodes, missing=[str(k)')\n"+marker)
    namespace=dict(vars(masked));exec(source,namespace)
    _,report=namespace['graph'](clear_count=44,zero_tail_bytes=0)
    nodes=report['debug_nodes'];busy=set();fixed=[]
    def reserve(at,n):
        assert not busy.intersection(range(at,at+n)),(at,n)
        busy.update(range(at,at+n));fixed.append((at,n))
    if early_headers:reserve(0,4) # Same-cost replacement for the four headers.
    else:
        for at in (0,16,32,48):reserve(at,1)
    outputs=resident_generate()[1]['video_output_cycles']
    assert outputs==report['video_output_cycles']
    for x in range(240):
        at=75+6*x
        if 209<=x<=216:continue
        if x==208:reserve(at,54);continue
        if 8<=x<232:
            reserve(at,4 if 104<=x<216 else 2)
        reserve(at+5,1)
    reserve(1519,1) # Old framebuffer base in r0:r1, preserved by the font.
    reserve(1520,1) # Black border output.
    reserve(1521,2) # Branch to unchanged 77-clock actor slot.
    gaps=[];at=0
    while at<1523:
        if at in busy:at+=1;continue
        begin=at
        while at<1523 and at not in busy:at+=1
        gaps.append(at-begin)
    required=sum(n[2]==2 for n in nodes)
    available=sum(n//2 for n in gaps)
    assert all(n[2] in (1,2,3) for n in nodes)
    # Three-clock gap selector occupies an interval too; ignoring its
    # placement only makes this capacity bound more generous.
    assert required>available
    return dict(early_headers=early_headers,pixel_body_clocks=1523,
        fixed_clocks=len(busy),node_clocks=sum(n[2] for n in nodes),
        free_clocks=sum(gaps),two_clock_operations_required=required,
        two_clock_slots_available=available,minimum_slot_shortfall=required-available,
        necessary_slot_test_passes=False,existing_44_erases_preserved=True,
        RGB_output_clocks_preserved=True,source_bytes=22,command_bytes=9,
        font_handoff_unchanged=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    paths=[Path(__file__),ROOT/'tools/native_direct_masked.py',ROOT/'tools/generate_triplet_pixels.py',ROOT/'tools/native_mac_strip.py']
    bindings={str(p.resolve()):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    report=dict(passed=True,analysis_only=True,runtime_integrated=False,ship_eligible=False,
        scope='full22 conditional-mask candidate with existing erase and output contract',
        not_a_general_impossibility_proof=True,cases=[analyze(),analyze(True)],source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report['cases'],indent=2))

if __name__=='__main__':main()
