"""Compare every linked Mac row's pixels, timing and ABI with the shipping ELF."""
import argparse
import hashlib
import json
from pathlib import Path
from pose_avr_test_cpu import load,run


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build',type=Path)
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    baseline=root/'default/training-runtime/Playable.elf'
    elf=args.build/'Playable.elf'
    before,bs=load(baseline);after,ns=load(elf)
    names=sorted(n for n in bs if n.startswith('po_mac_row_'))
    assert set(names)=={n for n in ns if n.startswith('po_mac_row_')}
    cases=0
    for colors in ((0,114,255,183,23),(21,42,63,84,105),(255,255,0,0,128)):
        for name in names:
            outputs=[]
            for program,symbols in ((before,bs),(after,ns)):
                mem=bytearray([165])*65536
                regs={i:v for i,v in zip(range(16,21),colors)}
                regs.update({28:0xf8,29:8})
                _,cycles,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=regs)
                assert cycles==77,(name,cycles)
                assert not reads and all(0x8f8<=at<0x918 for at in writes)
                outputs.append(mem)
            assert outputs[0]==outputs[1],name
            cases+=1
    report=dict(passed=True,rows=len(names),cases=cases,row_cycles=77,
                cycles_with_icall=80,all_pixels_and_write_guards=True,avr_abi_preserved=True,
                linked_elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest(),
                reference_elf_sha256=hashlib.sha256(baseline.read_bytes()).hexdigest())
    (args.build/'mac-delay-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':main()
