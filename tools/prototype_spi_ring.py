from pathlib import Path
import re,json,struct
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
s=(O/'ring_assets.h').read_text()
a={n:bytes(map(int,v.split(','))) for n,v in re.findall(r'const uint8_t (\w+)\[\].*?=\{([^}]+)\}',s)}
banks=json.loads((O/'ring-tile-banks.json').read_text());tiles=[]
for i,b in enumerate(banks):
 rows=a['po_ring_rows'+str(b)];tiles.append([rows[n*8:n*8+8] for n in a['po_ring_tiles'][i*8:i*8+8]])
triples=set()
for band in (0,1):
 for y in range(8):
  rows={t[y] for t,b in zip(tiles,banks) if b==band}
  for row in rows:
   triples.update(row[x:x+3] for x in range(6))
  for left in rows:
   for right in rows:
    triples.add(left[-2:]+right[:1]);triples.add(left[-1:]+right[:2])
print('All possible ring triples',len(triples))
print('spare common compressed sizes',[(e['name'],e['mac_referee_compressed_bytes']) for e in json.loads((O/'assets-report.json').read_text())])
# Restrict to legal HUD cells rather than arbitrary tile adjacency.
triples=set();maps=[]
for match in range(14):
 pf=(O/f'PF{match:02}.DAT').read_bytes();at=struct.unpack_from('<I',pf,40)[0]-32768
 mapping=list(pf[at:at+320]);maps.append(mapping)
 candidates=[{t} for t in mapping]
 for cell in (100,104,122,124,125,146,147,148,149,150,151):
  candidates[cell]=set(a['po_ring_digits'][10 if cell>=122 else 0:20 if cell>=122 else 10])
 candidates[103]=set(a['po_ring_digits'][:10])|{a['po_ring_bars'][0]}
 for cell in range(107,113):candidates[cell]=set(a['po_ring_bars'])
 for cell in range(114,120):candidates[cell]=set(a['po_ring_bars'])
 candidates[157]=set(a['po_ring_rounds'])
 for i,t in enumerate(mapping):candidates[i].add(t)
 for y in range(80):
  for x in range(8,248,3):
   cell=y//8*32+x//8;off=x%8
   for left in candidates[cell]:
    row=tiles[left][y%8]
    if off<=5:triples.add(row[off:off+3])
    else:
     for right in candidates[cell+1]:triples.add(row[off:]+tiles[right][y%8][:off-5])
print('Legal HUD triples',len(triples))
assert len(triples)<=256
lookup=sorted(triples);ids={t:i for i,t in enumerate(lookup)}
P=R/'default/spi-ring-prototype';P.mkdir(exist_ok=True)
(P/'palette.bin').write_bytes(bytes(lookup[i][channel] if i<len(lookup) else 0 for channel in range(3) for i in range(256)))
for match,mapping in enumerate(maps):
 rgb=b''.join(b''.join(tiles[t][y%8] for t in mapping[y//8*32+1:y//8*32+31]) for y in range(80))
 packed=bytes(ids[rgb[x:x+3]] for x in range(0,len(rgb),3))
 assert len(packed)==6400 and b''.join(lookup[v] for v in packed)==rgb
 (P/f'ring-{match:02}.bin').write_bytes(packed)
 pf=(O/f'PF{match:02}.DAT').read_bytes();base=struct.unpack_from('<I',pf,44)[0]
 assert base+6400<=32768+len(pf)<=131072
report=dict(lossless=True,legal_triples=len(triples),framebuffer_bytes=6400,reusable_compressed_block_bytes=min(e['mac_referee_compressed_bytes'] for e in json.loads((O/'assets-report.json').read_text())),all_14_fit=True,palette_sram_bytes=512,palette_flash_bytes=256,old_row_pixels_flash=2576,unmeasured='HUD update code, SRAM alignment and net linked flash')
(P/'report.json').write_text(json.dumps(report,indent=2))
print(report)

# Two SRAM palette pages and one flash page keep the loop at six clocks per
# pixel: the decrement fills the slot before pixel 1, leaving the LPM and
# taken branch exactly five clocks before pixel 2.
raster='''; Prototype loop only: setup, line timing and live HUD updates are not integrated.
; r2 = SRAM palette page; po_ring_third = 256-aligned flash palette.
; r17 = 80; SPI sequential read already active.
 rjmp .Lring_spi_first
.Lring_spi_third:
 out VIDEO_PORT,r20
.Lring_spi_first:
 mov ZH,r2
 in ZL,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 ld r20,Z
 out VIDEO_PORT,r20
 inc ZH
 ld r20,Z
 ldi ZH,hi8(po_ring_third)
 dec r17
 out VIDEO_PORT,r20
 lpm r20,Z
 brne .Lring_spi_third
 nop
 out VIDEO_PORT,r20
'''
(P/'raster-loop.inc').write_text(raster)
# Independently walk instruction costs and verify all 240 output instants.
ops=[];labels={}
for line in raster.splitlines():
 line=line.strip()
 if not line or line.startswith(';'):continue
 if line.endswith(':'):labels[line[:-1]]=len(ops)
 else:ops.append(line)
for match in range(14):
 data=(P/f'ring-{match:02}.bin').read_bytes()
 for y in range(80):
  stream=iter(data[y*80:(y+1)*80]);pc=0;clock=0;index=0;page=0;value=0;count=80;outputs=[];reads=[]
  while pc<len(ops):
   op=ops[pc];pc+=1;ins=op.split()[0]
   if ins=='rjmp':pc=labels[op.split()[1]];clock+=2
   elif ins=='mov':page=0;clock+=1
   elif ins=='in':index=next(stream);reads.append(clock);clock+=1
   elif ins=='ld':value=lookup[index][page];clock+=2
   elif ins=='lpm':value=lookup[index][2];clock+=3
   elif ins=='inc':page+=1;clock+=1
   elif ins=='ldi':page=2;clock+=1
   elif ins=='dec':count-=1;clock+=1
   elif ins=='brne':
    clock+=2 if count else 1
    if count:pc=labels[op.split()[1]]
   elif ins=='nop':clock+=1
   elif ins=='out':
    if 'VIDEO_PORT' in op:outputs.append((clock,value))
    clock+=1
   else:raise AssertionError(op)
  assert len(outputs)==240 and all(b[0]-a[0]==6 for a,b in zip(outputs,outputs[1:]))
  assert all(b-a==18 for a,b in zip(reads,reads[1:]))
  assert bytes(v for _,v in outputs)==b''.join(lookup[v] for v in data[y*80:(y+1)*80])
report.update(raster_rows_verified=14*80,pixel_cycles=6,spi_byte_cycles=18,runtime_integrated=False)
(P/'report.json').write_text(json.dumps(report,indent=2))
print('PASS: 1120 lossless SPI ring rows, six-clock pixels and 18-clock SPI cadence')
