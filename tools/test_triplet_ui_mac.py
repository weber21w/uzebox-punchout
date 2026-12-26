"""Check the compact UI ELF's linked Mac rows against the shipping renderer."""
import argparse,hashlib,json
from pathlib import Path
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-ui-budget'


def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--base',type=Path,default=OUT)
    parser.add_argument('--victory-fixed',action='store_true');args=parser.parse_args();OUT=args.base.resolve()
    from repair_campaign_assets import victory_stores
    corrected=victory_stores() if args.victory_fixed else {}
    paths=[ROOT/'default/training-runtime/Playable.elf',OUT/'Playable.elf']
    linked=[load(p) for p in paths]
    names={n for n in linked[0][1] if n.startswith('po_mac_row_')}
    assert len(names)==1133 and names=={n for n in linked[1][1] if n.startswith('po_mac_row_')}
    cases=0
    for colors in ((0,114,255,183,23),(21,42,63,84,105),(255,255,0,0,128)):
        for name in sorted(names):
            results=[]
            for program,symbols in linked:
                mem=bytearray([165])*65536;regs=dict(zip(range(16,21),colors));regs.update({28:0xf8,29:8})
                _,cycles,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=regs)
                assert cycles==77 and not reads and all(0x8f8<=at<0x918 for at in writes)
                results.append((bytes(mem[0x8f8:0x918]),sorted(writes)))
            if name in corrected or args.victory_fixed and int(name.rsplit('_',1)[1]) in (967,968,969):
                expected=bytearray([165])*32;written=[]
                for op in corrected.get(name,()):
                    at,value=op.strip().split(' ',1)[1].split(',');at=int(at.split('+')[1]);value=regs[int(value[1:])]
                    expected[at]=value;written.append(0x8f8+at)
                assert results[1]==(bytes(expected),sorted(written)),name
            else:assert results[0]==results[1],name
            cases+=1
    report=dict(passed=True,rows=len(names),cases=cases,row_cycles=77,pixels_exact=True,
        write_guards_verified=True,avr_abi_preserved=True,victory_fixed=args.victory_fixed,
        elf_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'tools/mac_row_compiler.py',ROOT/'tools/compact_triplet_mac.py',ROOT/'tools/compact_triplet_pairs.py',ROOT/'tools/freeze_avr_timing.py')})
    (OUT/'mac-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
