"""Lossless shared RGB rows for the fight HUD; tile maps live with each opponent."""
from pathlib import Path
import struct,json
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332

def build(root,out):
 rom=read_ines(root/'assets/punchout.nes')
 pixels=(root/'default/realtime/wide_background.bin').read_bytes()
 profiles=read_fight_profiles(rom.prg)[:14]
 pal=[rgb_to_uzebox332(NES_RGB[c]) for c in profiles[0].masked]
 rows=[[],[]]; tiles=[]
 def tile(raw,bank):
  ids=[]
  for y in range(8):
   row=bytes(raw[y*8:y*8+8])
   if row not in rows[bank]:rows[bank].append(row)
   ids.append(rows[bank].index(row))
  key=(bank,bytes(ids))
  if key not in tiles:tiles.append(key)
  return tiles.index(key)
 maps=[]
 for floor in (216,40,160,186):
  mapping=[]
  for ty in range(10):
   for tx in range(32):
    if tx in (0,31):mapping.append(0);continue
    raw=[(floor if ty>=6 and v==0 else pal[v]) for y in range(8) for x in range(8) for v in [pixels[(ty*8+y)*256+tx*8+x]]]
    mapping.append(tile(raw,int(ty>=6)))
  maps.append(mapping)
 digits=[]
 for background in (0,pal[0]):
  for d in range(10):
   g=d+1;mask=[rom.chr_rom[g*16+y]|rom.chr_rom[g*16+y+8] for y in range(8)]
   digits.append(tile([255 if mask[y]&(128>>x) else background for y in range(8) for x in range(8)],0))
 bars=[]
 for n in range(9):
  bars.append(tile([255 if 1<=y<=6 and x<n else 0 for y in range(8) for x in range(8)],0))
 rounds=[]
 for d,mask in enumerate(((2,6,2,2,7),(6,1,2,4,7),(6,1,2,1,6))):
  # The small round digit sits inside the original ROUND panel.
  raw=[pal[pixels[(32+y)*256+232+x]] for y in range(8) for x in range(8)]
  for y in range(5):
   for x in range(3):raw[(y+3)*8+x+2]=255 if mask[y]&(4>>x) else pal[0]
  rounds.append(tile(raw,0))
 assert max(map(len,rows))<256, list(map(len,rows))
 header=['#include <avr/pgmspace.h>']
 def arr(name,data,alignment=1):
  header.append('const uint8_t '+name+'[] PROGMEM __attribute__((aligned('+str(alignment)+')))={'+','.join(map(str,data))+'};')
 arr('po_ring_rows0',b''.join(rows[0]),8);arr('po_ring_rows1',b''.join(rows[1]),8)
 arr('po_ring_tiles',b''.join(t[1] for t in tiles),8)
 (out/'ring-tile-banks.json').write_text(json.dumps([t[0] for t in tiles]))
 arr('po_ring_digits',digits);arr('po_ring_bars',bars);arr('po_ring_rounds',rounds)
 (out/'ring_assets.h').write_text('\n'.join(header)+'\n')
 asset_report=json.loads((out/'assets-report.json').read_text())
 for i in range(14):
  path=out/f'PF{i:02}.DAT';data=bytearray(path.read_bytes());at=struct.unpack_from('<I',data,40)[0]-32768
  if not at:at=len(data)
  data=data[:at];struct.pack_into('<I',data,40,at+32768)
  data+=bytes(maps[0 if i<3 else 1 if i<7 else 2 if i<13 else 3]);data+=bytes((-len(data))%512)
  assert len(data)<=98304,(i,len(data))
  struct.pack_into('<I',data,4,len(data));path.write_bytes(data)
  asset_report[i]['spi_bytes']=len(data)
 (out/'assets-report.json').write_text(json.dumps(asset_report,indent=2))
 report=dict(rows=list(map(len,rows)),tiles=len(tiles),asset_bytes=sum(map(len,rows))*8+len(tiles)*8+len(digits)+len(bars)+len(rounds),max_spi_bytes=max((out/f'PF{i:02}.DAT').stat().st_size for i in range(14)))
 (out/'ring-report.json').write_text(json.dumps(report,indent=2));print('RING',report)

if __name__=='__main__':
 root=Path(__file__).resolve().parents[1];build(root,root/'default/playable')
