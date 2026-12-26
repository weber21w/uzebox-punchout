"""Check linked aligned and native triplet encoders against an independent model."""
import argparse
import hashlib
import json
from pathlib import Path
import random

from pose_avr_test_cpu import load,run


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build',type=Path)
    args=parser.parse_args()
    elf=args.build/'Playable.elf'
    program,symbols=load(elf)
    scratch=symbols['po_lines']&65535
    aligned=symbols['po_crowd_lookup']&65535
    assert scratch%256<=192 and aligned%256==0
    rng=random.Random(0xc04d)
    disp=bytes(rng.randrange(256) for _ in range(64))
    table=bytes(rng.randrange(192) for _ in range(256))
    cases=0
    savings={}
    timings={}

    def check(pixels,odd):
        nonlocal cases
        count=len(pixels)//3
        nibbles=([10] if odd else [])+pixels
        if len(nibbles)&1:nibbles.append(11)
        packed=bytes((a<<4)|b for a,b in zip(nibbles[::2],nibbles[1::2]))
        expected=bytes(64+table[((a|(b<<4))+disp[(c<<2)|(a>>2)])&255]
                       for a,b,c in zip(pixels[::3],pixels[1::3],pixels[2::3]))
        cycles=[]
        for name,base in (('CrowdEncode',scratch+64),('CompactCrowdEncode',aligned)):
            mem=bytearray([165])*65536
            mem[scratch:scratch+64]=disp
            mem[base:base+256]=table
            src,dst=0x700+odd,0x900+odd
            mem[src:src+len(packed)]=packed
            wanted=bytearray(mem);wanted[dst:dst+count]=expected
            _,elapsed,_,writes,reads=run(program,symbols[name],mem,dst&255,0,0,0,
                registers={25:dst>>8,22:src&255,23:src>>8,20:count,18:odd})
            assert mem==wanted,(name,count,odd,pixels)
            assert all(dst<=a<dst+count for a in writes)
            assert all(src<=a<src+len(packed) or scratch<=a<scratch+64 or base<=a<base+256 for a in reads)
            cycles.append(elapsed)
        expected_saving=9*count-((4+odd) if count&1 else (3+3*odd)) if count else 1
        assert cycles[0]-cycles[1]==expected_saving,(count,odd,cycles)
        key=f'{count}:{odd}'
        savings[key]=cycles[0]-cycles[1]
        timings[key]=dict(native=cycles[0],compact=cycles[1])
        cases+=1

    for key in range(4096):
        for odd in (0,1):check([key>>8,(key>>4)&15,key&15],odd)
    for count in (0,2,3,7,23,31,32,63,254,255):
        for odd in (0,1):
            for _ in range(8):check([rng.randrange(16) for _ in range(count*3)],odd)
    report=dict(passed=True,cases=cases,all_triplets_and_nibble_alignments=True,
        output_and_read_guards=True,avr_abi_preserved=True,cycles_saved_by_triplet_count=savings,
        cycles_by_triplet_count_and_alignment=timings,
        linked_elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest())
    (args.build/'compact-encoder-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':main()
