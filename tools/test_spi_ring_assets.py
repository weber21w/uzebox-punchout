"""Check SPI lifetimes, lossless assets, and arbitrary adjacent live HUD changes."""
from pathlib import Path
import json,struct,random,re
from resident_lz import unpack
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
report=json.loads((O/'ring-spi-report.json').read_text());lookup=[bytes(v) for v in report['lookup']];colors=report['hud_colors'];ids={v:i for i,v in enumerate(lookup)}
def code(t):return colors.index(t[0])*25+colors.index(t[1])*5+colors.index(t[2])
header=(O/'ring_assets.h').read_text()
codes=bytes(map(int,re.search(r'po_ring_codes\[\].*?=\{([^}]+)',header)[1].split(',')))
symbols={l.split()[-1]:int(l.split()[0],16) for l in (O/'symbols.txt').read_text().splitlines() if len(l.split())>=3}
start=symbols['po_storage'];palette=(start+255)&~255
assert palette+256+len(lookup)<=start+620
assert len(lookup)+26<=144 and 144+len(lookup)<=256
# The third column now shares the first SRAM page, beyond the HUD cache.
flash=(O/'Playable.bin').read_bytes()
for column,name in enumerate(('po_ring_first','po_ring_second','po_ring_third')):
 at=symbols[name];assert flash[at:at+len(lookup)]==bytes(t[column] for t in lookup)
cells=[100,103,104]+[c for i in range(6) for c in (107+i,114+i,146+i)]+[122,124,125,157]
rng=random.Random(2303);changes=0
for m in range(14):
 pf=(O/f'PF{m:02}.DAT').read_bytes();source,dest=struct.unpack_from('<II',pf,40);at=source-32768
 size,blocks=struct.unpack_from('<HH',pf,at);raw=unpack(pf[at+4:at+size],blocks*256)
 assert raw==(O/f'ring-spi-{m:02}.bin').read_bytes() and len(raw)==7168
 assert 65536<=dest and dest+len(raw)<=32768+len(pf)<=131072
 assert source+size<=dest and pf[20]*256<=32768
 frame=bytearray(raw[:6400]);expected=bytearray(b''.join(lookup[v] for v in frame))
 for trial in range(40):
  for cell in cells:
   tile=rng.randrange(29,32) if cell==157 else rng.choice([*range(20,29),*range(32,45)]) if cell in (*range(107,113),*range(114,120)) else rng.choice([*range(10),20]) if cell==103 else rng.randrange(10,20) if cell>=122 else rng.randrange(10)
   x=(cell%32-1)*8;shift=x%3;count=(shift+10)//3
   for row in range(8):
    y=cell//32*8+row;a=y*80+x//3
    glyph=bytes(colors[(raw[6400+tile*16+row*2+k//4]>>(6-2*(k%4)))&3] for k in range(8))
    old=frame[a:a+count]
    assert all(codes[v]==code(lookup[v]) for v in old),('HUD edge color omitted',cell,row,old)
    pixels=bytearray(b''.join(lookup[v] for v in old));pixels[shift:shift+8]=glyph
    frame[a:a+count]=bytes(ids[bytes(pixels[j:j+3])] for j in range(0,len(pixels),3))
    expected[y*240+x:y*240+x+8]=glyph
   changes+=1
  assert b''.join(lookup[v] for v in frame)==expected
print('PASS 14 ring packages, SRAM/SPI lifetimes, and',changes,'random HUD tile changes without neighbor damage')
