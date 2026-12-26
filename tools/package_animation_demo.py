"""Package the AVR binary using the standard 512-byte UZE header."""
import struct
import zlib
import argparse
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out', type=Path,
                    default=Path(__file__).resolve().parents[1] / 'build/animation-demo',
                    help='Directory containing PunchOutDemo.bin; also receives the .uze')
out = parser.parse_args().out
data = (out / 'PunchOutDemo.bin').read_bytes()
if not 0 < len(data) <= 61440:
    raise SystemExit('Demo exceeds the 60 KiB application area')
header = bytearray(512)
header[:6] = b'UZEBOX'
header[6] = 1
struct.pack_into('<IH', header, 8, len(data), 2026)
title = b'PunchOut Animation Demo'
header[14:14+len(title)] = title
description = b'Little Mac and Glass Joe. Start: pause. Select: restart.'
# Peripheral flags are for optional mouse/keyboard; zero selects standard SNES.
header[339:339+len(description)] = description
struct.pack_into('<I', header, 334, zlib.crc32(data))
result = out / 'PunchOutDemo.uze'
result.write_bytes(header + data)
assert result.stat().st_size == 512 + len(data)
print(result)
