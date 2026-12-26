"""Verify program CRC and every bundled resource, including sector boundaries."""
from pathlib import Path
import struct,zlib,json,hashlib
root=Path(__file__).resolve().parents[1];out=root/'default/realtime'
b=(root/'default/PUNCHOUT.UZE').read_bytes()
assert b[:6]==b'UZEBOX' and b[6]==1 and b[409]==2
n=struct.unpack_from('<I',b,8)[0];assert 0<n<=61440
assert b[512:512+n]==(out/'Realtime.bin').read_bytes()
assert zlib.crc32(b[512:512+n])==struct.unpack_from('<I',b,334)[0]
assert b[512+n:121*512]==bytes(61440-n)
d=b[121*512:122*512];assert d[:5]==b'PRB1\x0e'
end=122*512
for i in range(14):
    start,sectors=struct.unpack_from('<HH',d,8+4*i)
    assert start*512==end
    resource=b[start*512:(start+sectors)*512]
    assert resource==(out/f'RT{i:02d}.DAT').read_bytes()
    assert struct.unpack_from('<I',resource,4)[0]==len(resource)
    end=(start+sectors)*512
assert len(b)==end
print(f'PASS: program CRC and all 14 embedded resources; {len(b)} bytes, SHA256 {hashlib.sha256(b).hexdigest()}')
