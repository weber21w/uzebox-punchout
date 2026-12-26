"""Extract the supplied Rev A ROM's native Mac command tables and streams."""
import argparse
import hashlib
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--project-root', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--check', action='store_true')
    args = p.parse_args()
    root = args.project_root.resolve()
    rom = (root / 'assets/punchout.nes').read_bytes()
    assert hashlib.sha256(rom).hexdigest() == '0435f6d9bcfeb474a592c3a950530a99c03a6f6cacff793dc88f822bb8cc6952', 'Unexpected source ROM revision'
    data = rom[16 + 11*8192 + 0x1800:16 + 12*8192]
    text = '/* Generated from assets/punchout.nes, bank $0B:$9800-$9FFF. */\n'
    text += 'static const u8 po_mac_sequence_data[2048] PROGMEM = {\n'
    text += '\n'.join(','.join('0x%02X' % v for v in data[i:i+16]) + ',' for i in range(0, len(data), 16))
    text += '\n};\n'
    destination = root / 'src/PunchOutMacSequenceData.h'
    if args.check:
        assert destination.read_text() == text, 'Stale Mac command data; rerun generator'
    else:
        destination.write_text(text)
    print('Mac command data matches supplied Rev A ROM: 2048 bytes')


if __name__ == '__main__':
    main()
