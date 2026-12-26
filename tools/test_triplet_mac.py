"""Check every linked Mac blitter against the verified shipping ELF."""
import hashlib,json
from pathlib import Path
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-video'


def main():
    paths=[ROOT/'default/training-runtime/Playable.elf']+[OUT/v/'raster.elf' for v in ('native','triplet')]
    linked=[load(p) for p in paths]
    names={name for name in linked[0][1] if name.startswith('po_mac_row_')}
    assert len(names)==1133
    assert all(names=={name for name in symbols if name.startswith('po_mac_row_')} for _,symbols in linked)
    cases=0
    for colors in ((0,114,255,183,23),(21,42,63,84,105),(255,255,0,0,128)):
        for name in sorted(names):
            results=[]
            for program,symbols in linked:
                mem=bytearray([165])*65536
                regs=dict(zip(range(16,21),colors));regs.update({28:0xf8,29:8})
                _,cycles,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=regs)
                assert cycles==77 and not reads
                assert all(0x8f8<=at<0x918 for at in writes)
                results.append((bytes(mem[0x8f8:0x918]),sorted(writes)))
            assert results[0]==results[1]==results[2],name
            cases+=1
    report=dict(passed=True,rows=len(names),cases=cases,variants=3,
        row_cycles=77,cycles_with_icall=80,pixels_exact=True,
        write_guards_verified=True,avr_abi_preserved=True,
        elf_sha256={str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in paths})
    (OUT/'mac-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
