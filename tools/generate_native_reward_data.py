"""Extract the native star animation lookup from the supplied ROM."""
import argparse
import hashlib
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--project-root',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--check',action='store_true')
    args=p.parse_args();root=args.project_root.resolve()
    rom=(root/'assets/punchout.nes').read_bytes()
    assert hashlib.sha256(rom).hexdigest()=='0435f6d9bcfeb474a592c3a950530a99c03a6f6cacff793dc88f822bb8cc6952'
    data=rom[16+7*8192+0x9FD:16+7*8192+0xA7D]
    text='/* Bank $07:$89FD-$8A7C, star animation indexed by the native byte counter. */\n'
    text+='static const u8 star_frames[128] PROGMEM = {\n'+','.join('0x%02X'%v for v in data)+'\n};\n'
    path=root/'src/PunchOutNativeRewardsData.h'
    if args.check: assert path.read_text()==text, 'Stale star animation lookup'
    else: path.write_text(text)
    print('Native star lookup matches supplied ROM: 128 bytes')


if __name__=='__main__':main()
