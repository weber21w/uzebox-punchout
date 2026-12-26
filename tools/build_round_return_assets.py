"""Later-round captures with a shared live HUD and atomic 16-KiB buffers.

Commands live uncompressed in banks 2/3. This trades SD bytes for flash and
avoids runtime command inflation. Only the consumed entrance replaces a fight.
"""
from pathlib import Path
from itertools import product
import hashlib,json,pickle,struct,zlib
from collections import Counter
from capture_round_returns import capture
from capture_bout_intros import capture_native
from compact_hud import source,crop_rgb,crop_ring,reference
from build_bout_intros import changes
from extract_playable_audio import encode
R=Path(__file__).resolve().parents[1];B=R/'build/complete-round-returns'
STRIDE=16384;HEIGHT=192;FRAME=15360;RING=123904

def glyph(raw,tile,y,x,colors):
 value=raw[6400+tile*16+y*2+x//4]
 return colors[(value>>(6-2*(x%4)))&3]

def hud_codes(raw,report):
 """Every possible digit/bar triplet, including adjacent glyph boundaries."""
 lookup={bytes(t):i+64 for i,t in enumerate(report['lookup'])};pixels=source()
 cells={100:list(range(10)),103:[20,*range(10)],104:list(range(10))}
 cells.update({c:list(range(20,29)) for c in (*range(107,113),*range(114,120))})
 cells.update({c:list(range(10,20)) for c in (122,124,125)})
 owner={x:(cell,x-(cell%32-1)*8) for cell in cells for x in range((cell%32-1)*8,(cell%32-1)*8+8)}
 codes={lookup[pixels[a:a+3]] for a in range(0,len(pixels),3)}
 for y in range(16):
  for x in range(0,240,3):
   active=sorted({owner[px][0] for px in range(x,x+3) if 4<=y<12 and px in owner})
   for tiles in product(*(cells[c] for c in active)):
    selected=dict(zip(active,tiles));triple=bytearray(pixels[y*240+x:y*240+x+3])
    for dx in range(3):
     if 4<=y<12 and x+dx in owner:
      c,sx=owner[x+dx];triple[dx]=glyph(raw,selected[c],y-4,sx,report['hud_colors'])
    codes.add(lookup[bytes(triple)])
 return codes

def capture_cached(match,rn):
 path=B/f'm{match:02}-r{rn}.bin'
 if path.exists():return pickle.loads(zlib.decompress(path.read_bytes()))
 # Joe's full intermission capture is checked against real FCEUX.
 old=R/f'build/round-return-prototype/m{match:02}-r{rn}.bin'
 if old.exists():d=pickle.loads(zlib.decompress(old.read_bytes()))
 else:d=capture(match,rn,capture_native(match)['handoff_ram'])
 path.write_bytes(zlib.compress(pickle.dumps(d),9));return d

def build_one(match,rn,report,reserved):
 d=capture_cached(match,rn);raw_ring=(R/f'default/playable/ring-spi-{match:02}.bin').read_bytes()
 ring=bytearray(crop_ring(raw_ring,report['lookup']));ring[:6400]=bytes(v+64 for v in ring[:6400])
 fixed={i:bytes(report['lookup'][i-64]) for i in reserved}
 palette=[None]*256
 for i,t in fixed.items():palette[i]=t
 buffers=[None,None];front=0;previous=set();old_palette=bytes(768);frames=[];events=[]
 template=source();first=d['frames'][0][0];peak=0
 for tick,native in d['frames'][:-1]:
  pixels=bytearray(crop_rgb(native))
  # The compact live HUD keeps the fight palette while the ring follows its
  # native entry fade. Its timer still follows the original entry clock.
  timer=bytes(pixels[:16*240]);pixels[:16*240]=template
  if tick>=d['clock_start']:
   for y in range(4,12):
    for lo in (200,216,224):
     for x in range(lo,lo+8):pixels[y*240+x]=255 if timer[y*240+x]==255 else 216
  triples=[bytes(pixels[a:a+3]) for a in range(0,len(pixels),3)];used=set(triples)
  protected=used|previous|set(fixed.values());peak=max(peak,len(protected))
  mapping={v:i for i,v in enumerate(palette) if v is not None}
  for t in sorted(used):
   if t in mapping:continue
   slot=next((i for i,v in enumerate(palette) if i not in reserved and v not in protected),None)
   assert slot is not None,(match,rn,tick,'palette capacity',len(protected))
   if palette[slot] is not None:del mapping[palette[slot]]
   palette[slot]=t;mapping[t]=slot
  pal=bytes(palette[i][c] if palette[i] else 0 for c in range(3) for i in range(256))
  codes=bytearray(mapping[t] for t in triples)
  # HUD IDs must be identical to the fast ring glyph renderer's codes.
  ring_lookup={bytes(t):i+64 for i,t in enumerate(report['lookup'])}
  for i,t in enumerate(triples[:16*80]):
   assert t in ring_lookup,(match,rn,tick,'HUD fade needs a reserved shade',t)
   codes[i]=ring_lookup[t]
  assert bytes(pal[c*256+v] for v in codes for c in range(3))==pixels
  if buffers[0] is None:
   base=bytearray(512)+pal+codes+bytes(STRIDE-FRAME)+codes
   buffers=[bytes(codes),bytes(codes)]
  else:
   events.append(tick-first)
   for a,p in changes(old_palette,pal):
    # The live HUD is always reserved. Other colors cannot change under
    # the current visible frame while a future frame is prepared.
    visible=set(buffers[front])
    assert all((a+j)%256 not in visible or old_palette[a+j]==v for j,v in enumerate(p))
    events.append((32768+a,bytes(p)))
   back=1-front
   events.extend((a+(16384 if back else 0),bytes(p)) for a,p in changes(buffers[back],codes,6))
   events.append((65531,None));buffers[back]=bytes(codes);front=back
  frames.append((tick-first,bytes(pixels)));old_palette=pal;previous=used
 # Finish with bank-0's first buffer so a later resource reload cannot
 # overwrite the last visible entrance frame at SPI address 32768.
 if front:
  events.append(d['duration']-first)
  events.extend((a,bytes(p)) for a,p in changes(buffers[0],buffers[1],6))
  events.append((65531,None));front=0
 events.extend((d['duration']-first,(65534,None)))
 base+=bytes((-len(base))%512);audio=len(base)
 base+=struct.pack('<5H',10,0,0,0,0)+encode(d['audio'][first:],None)+bytes(17)
 payloads=sorted({p for e in events if isinstance(e,tuple) for p in [e[1]] if p is not None},key=lambda p:(-len(p),p))
 pool=bytearray();offsets={}
 for p in payloads:
  at=pool.find(p)
  if at<0:at=len(pool);pool+=p
  offsets[p]=at
 pool_base=65536;base+=bytes(pool_base-len(base))+pool
 assert len(base)<=RING,(match,rn,'dictionary pointer capacity',len(base))
 commands=bytearray()
 for e in events:
  if isinstance(e,int):commands+=struct.pack('<H',e);continue
  dst,p=e;commands+=struct.pack('<H',dst)
  if p is not None:commands+=struct.pack('<BH',len(p),offsets[p])
 base+=bytes(RING-len(base))+ring
 assert len(base)==131072
 base+=commands+bytes(256);base+=bytes((-len(base))%512)
 assert len(base)<=262144,(match,rn,'SPI capacity',len(base))
 base[:4]=b'PSC2';struct.pack_into('<I',base,4,len(base));struct.pack_into('<HBB',base,8,audio,1,0)
 base[260:264]=b'DBR2'
 ram=d['handoff_ram'];seconds=180-(ram[0x302]*60+ram[0x304]*10+ram[0x305])
 base[272:277]=bytes((seconds//60,seconds%60,ram[0x306],ram[0x307],2))
 path=B/f'm{match:02}-r{rn}.DAT';path.write_bytes(base)
 meta=dict(match=match,round=rn,bytes=len(base),frames=len(frames),duration=d['duration']-first,
  commands_bytes=len(commands),dictionary_bytes=len(pool),palette_peak=peak,reserved_hud_entries=len(reserved),
  ring_source=RING,display_lines=HEIGHT,buffer_stride=STRIDE,clock=list(base[272:277]),
  capture_sha256=hashlib.sha256((B/f'm{match:02}-r{rn}.bin').read_bytes()).hexdigest())
 path.with_suffix('.json').write_text(json.dumps(meta,indent=2)+'\n');print(meta,flush=True)
 return bytes(base)

def ensure_assets():
 B.mkdir(exist_ok=True)
 report=json.loads((R/'default/playable/ring-spi-report.json').read_text())
 raw=(R/'default/playable/ring-spi-00.bin').read_bytes();reserved=hud_codes(raw,report)
 digest=hashlib.sha256(Path(__file__).read_bytes()+(R/'assets/hud/fight-hud.png').read_bytes()).hexdigest()
 stamp=B/'build.json'
 if not stamp.exists() or json.loads(stamp.read_text()).get('key')!=digest:
  for match in range(14):
   for rn in (2,3):build_one(match,rn,report,reserved)
  stamp.write_text(json.dumps(dict(key=digest),indent=2)+'\n')
 return {(m,rn):(B/f'm{m:02}-r{rn}.DAT').read_bytes() for m in range(14) for rn in (2,3)}

if __name__=='__main__':ensure_assets()
