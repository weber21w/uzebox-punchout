"""Validate original-ROM NMI replay against recorded NesHawk game updates."""
import argparse,hashlib,json
from pathlib import Path
from nes_fight_reference import NesFight
from tas_movie import read_movie

R=Path(__file__).resolve().parents[1];O=R/'build/attack-fuzz';O.mkdir(exist_ok=True)
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--updates',type=int,default=256);args=p.parse_args()
ref=R/'build/fidelity-reference/tas-bk2';raw=(ref/'ram.bin').read_bytes()
rows=[raw[i:i+2048] for i in range(0,len(raw),2048)]
start=next(i for i,r in enumerate(rows) if r[0x300]==1 and r[0x50]==129 and r[0x90]==129 and r[0x51]==128 and r[0x91]==0)
ids=list(map(int,(ref/'frames.txt').read_text().splitlines()));_,buttons=read_movie(R/'assets/mchazardv2-miketysonspunchout.bk2')
fields=(0x50,0x51,0x90,0x91,0xa1,0xb0,0xb1,0x391,0x398,0x323,0x324,0x342,0x19,0xd0)
nes=NesFight(snapshot=rows[start])
for i in range(args.updates):
    actual=nes.frame(buttons[ids[start+i+1]-1][1]);expected=rows[start+i+1]
    differences=[(hex(a),actual[a],expected[a]) for a in fields if actual[a]!=expected[a]]
    assert not differences,(i+1,differences)
report=dict(passed=True,updates=args.updates,checked_addresses=list(map(hex,fields)),reference='NesHawk completed updates at $A6D4',
    reference_ram_sha256=hashlib.sha256(raw).hexdigest(),
    runner_sha256=hashlib.sha256((R/'tools/nes_fight_reference.py').read_bytes()).hexdigest(),
    rom_sha256=hashlib.sha256((R/'assets/punchout.nes').read_bytes()).hexdigest())
(O/'nes-reference-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
