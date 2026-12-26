"""Recover all 256 NES background pixels and share tiles across match palettes."""
from pathlib import Path
import json
from build_animation_demo import mac_background
from build_spi_fight_assets import Renderer,extract_background,pattern_row,mmc2_trigger_for_address
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332

def build(root):
 rom=read_ines(root/'assets/punchout.nes')
 bg,bank=mac_background(rom,extract_background(rom.prg),0)
 high=Renderer(rom.chr_rom,bg).prime_high_latch(0);rows=[]
 for y in range(224):
  row=[]
  for i in range(34):
   tile,fy,pal=bg.fetch(y,i);lo,hi=pattern_row(rom.chr_rom,bank&31 if high else 0,tile,fy)
   for bit in range(7,-1,-1):
    v=((lo>>bit)&1)|(((hi>>bit)&1)<<1);row.append(pal*4+v if v else 0)
   trigger=mmc2_trigger_for_address(0x1000+tile*16+fy+8)
   if trigger:high=trigger-1
  rows.append(row[:256])
 for y in range(128,224):
  for x in range(86,194):rows[y][x]=0
 assert all(not rows[y][x] for y in range(80,224) for x in range(16,240))
 profiles=read_fight_profiles(rom.prg)[:14]
 tiles=[];maps=[];map_ids=[];side_rows=[];side_maps=[];floors=[]
 def unique(items,item):
  if item not in items:items.append(item)
  return items.index(item)
 for profile in profiles:
  pal=[rgb_to_uzebox332(NES_RGB[c]) for c in profile.masked];floors.append(pal[0])
  mapping=[]
  for ty in range(10):
   for tx in range(32):
    tile=bytes(pal[rows[ty*8+y][tx*8+x]] for y in range(8) for x in range(8))
    mapping.append(unique(tiles,tile))
  map_ids.append(unique(maps,mapping))
  side=[]
  for y in range(80,232):
   row=bytes(pal[rows[y][x]] if y<224 else pal[0] for x in [*range(16),*range(240,256)])
   side.append(unique(side_rows,row)*32)
  side_maps.append(side)
 def array(name,data,ctype='uint8_t'):
  return f'const {ctype} {name}[] PROGMEM={{'+','.join(map(str,data))+'};'
 header=['/* Full NES background; shared across original matchup palettes. */','#include <avr/pgmspace.h>',
  array('po_bg_tiles',b''.join(tiles)),array('po_bg_maps',sum(maps,[]),'uint16_t'),array('po_bg_map_ids',map_ids),
  array('po_side_pixels',b''.join(side_rows)),array('po_side_rows',sum(side_maps,[]),'uint16_t'),array('po_floors',floors)]
 out=root/'default/realtime';(out/'wide_assets.h').write_text('\n'.join(header)+'\n')
 (out/'wide_background.bin').write_bytes(bytes(v for row in rows for v in row))
 (out/'wide_background.json').write_text(json.dumps({'width':256,'tiles':len(tiles),'maps':len(maps),'side_rows':len(side_rows),'floors':floors,'nes_floors':[p.masked[0] for p in profiles]},indent=2)+'\n')
 print('Wide background:',len(tiles),'tiles,',len(maps),'shared maps;',len(set(floors)),'floor colors')
 return floors

if __name__=='__main__':build(Path(__file__).resolve().parents[1])
