"""Resident SPI ring images and mutable HUD glyphs; no ring pixel rows in flash."""
from pathlib import Path
import re,json,struct
from resident_lz import pack,unpack

def build(root,out):
 s=(out/'ring_assets.h').read_text()
 a={n:bytes(map(int,v.split(','))) for n,v in re.findall(r'const uint8_t (\w+)\[\].*?=\{([^}]+)\}',s)}
 banks=json.loads((out/'ring-tile-banks.json').read_text());tiles=[]
 for i,b in enumerate(banks):
  rows=a['po_ring_rows'+str(b)];tiles.append([rows[n*8:n*8+8] for n in a['po_ring_tiles'][i*8:i*8+8]])
 triples=set();maps=[]
 for match in range(14):
  pf=(out/f'PF{match:02}.DAT').read_bytes();at=struct.unpack_from('<I',pf,40)[0]-32768
  mapping=list(pf[at:at+320]);maps.append(mapping);candidates=[{t} for t in mapping]
  for cell in (100,104,122,124,125,146,147,148,149,150,151):
   candidates[cell].update(a['po_ring_digits'][10 if cell>=122 else 0:20 if cell>=122 else 10])
  candidates[103].update(a['po_ring_digits'][:10]);candidates[103].add(a['po_ring_bars'][0])
  for cell in (*range(107,113),*range(114,120)):candidates[cell].update(a['po_ring_bars'])
  candidates[157].update(a['po_ring_rounds'])
  for y in range(80):
   for x in range(8,248,3):
    cell=y//8*32+x//8;off=x%8
    for left in candidates[cell]:
     row=tiles[left][y%8]
     if off<=5:triples.add(row[off:off+3])
     else:
      for right in candidates[cell+1]:triples.add(row[off:]+tiles[right][y%8][:off-5])
 lookup=sorted(triples);assert len(lookup)<=108 # two partial pages fit the 620-byte shared scratch
 ids={t:i for i,t in enumerate(lookup)}
 colors=sorted({v for group in ('po_ring_digits','po_ring_bars','po_ring_rounds') for t in a[group] for row in tiles[t] for v in row})
 # Boundary triplets also contain the ring's gold/red separators. Keep
 # glyph colors first so their 2-bit encoding remains unchanged.
 cells=[100,103,104]+[c for i in range(6) for c in (107+i,114+i,146+i)]+[122,124,125,157]
 for mapping in maps:
  for cell in cells:
   x=(cell%32-1)*8;start=x//3*3+8;end=(x//3+(x%3+10)//3)*3+8
   for row in range(8):
    for px in range(start,end):
     v=tiles[mapping[cell//32*32+px//8]][row][px%8]
     if v not in colors:colors.append(v)
 assert len(colors)==5,colors
 def code(t):return colors.index(t[0])*25+colors.index(t[1])*5+colors.index(t[2])
 codes=[code(t) if all(v in colors for v in t) else 0 for t in lookup]
 inverse=[255]*125
 for i,t in enumerate(lookup):
  if all(v in colors for v in t):inverse[code(t)]=i
 glyph_ids=a['po_ring_digits']+a['po_ring_bars']+a['po_ring_rounds']
 glyphs=bytes(colors.index(v) for t in glyph_ids for row in tiles[t] for v in row)
 assert len(glyphs)==2048 and max(glyphs)<4
 glyphs=bytes(sum(glyphs[a+k]<<(6-2*k) for k in range(4)) for a in range(0,2048,4))
 # Compact 3x5 BACK/TITLE glyphs and block cursor share HUD bar strokes.
 glyphs+=bytes([0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,168,0,136,0,160,0,136,0,168,0,0,0,0,0,0,0,168,0,136,0,168,0,136,0,136,0,0,0,0,0,0,0,168,0,128,0,128,0,128,0,168,0,0,0,0,0,0,0,136,0,160,0,128,0,160,0,136,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,168,0,32,0,32,0,32,0,32,0,0,0,0,0,0,0,128,0,128,0,128,0,128,0,128,0,128,0,0,0,0,0,168,0,32,0,32,0,32,0,32,0,0,0,0,0,0,0,128,0,128,0,128,0,128,0,168,0,0,0,0,0,0,0,168,0,128,0,160,0,128,0,168,0,0,0,0,0,0,0,170,170,170,170,170,170,170,170,170,170,170,170,0,0])
 header=['#include <avr/pgmspace.h>',f'#define PO_RING_COLORS {len(lookup)}','#define PO_RING_BLOCKS 28']
 def arr(n,data,align=1):header.append('const uint8_t '+n+'[] PROGMEM __attribute__((aligned('+str(align)+')))={'+','.join(map(str,data))+'};')
 from fade_assets import fade_data
 arr('po_fade_map',fade_data()[256:])
 arr('po_ring_third',[t[2] for t in lookup])
 arr('po_ring_first',[t[0] for t in lookup]);arr('po_ring_second',[t[1] for t in lookup])
 arr('po_ring_codes',codes);arr('po_ring_inverse',inverse)
 arr('po_ring_digits',range(20));arr('po_ring_bars',range(20,29));arr('po_ring_rounds',range(29,32))
 (out/'ring_assets.h').write_text('\n'.join(header)+'\n')
 reports=[]
 for match,mapping in enumerate(maps):
  rgb=b''.join(b''.join(tiles[t][y%8] for t in mapping[y//8*32+1:y//8*32+31]) for y in range(80))
  frame=bytes(ids[rgb[x:x+3]] for x in range(0,len(rgb),3))
  assert b''.join(lookup[v] for v in frame)==rgb
  raw=frame+glyphs
  raw+=bytes((-len(raw))%256);assert len(raw)==7168
  packed=pack(raw,15);assert unpack(packed,len(raw))==raw
  blob=struct.pack('<HH',4+len(packed),len(raw)//256)+packed
  path=out/f'PF{match:02}.DAT';pf=bytearray(path.read_bytes());at=struct.unpack_from('<I',pf,40)[0]-32768
  pf=pf[:at]+blob;pf+=bytes((-len(pf))%512);struct.pack_into('<I',pf,4,len(pf));path.write_bytes(pf)
  (out/f'ring-spi-{match:02}.bin').write_bytes(raw)
  reports.append(dict(match=match,source_bytes=len(blob),decoded_bytes=len(raw),framebuffer_bytes=6400))
 (out/'ring-spi-report.json').write_text(json.dumps(dict(triples=len(lookup),hud_colors=colors,lookup= [list(t) for t in lookup],resources=reports),indent=2))
 print('SPI RING',len(lookup),'triples; source bytes', [r['source_bytes'] for r in reports],flush=True)
