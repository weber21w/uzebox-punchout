from pathlib import Path
import json,struct,re,sys
from pose_codec import pack
from fight_sprite_palette import fight_sprite_palette
from capture_bout_intros import capture
from extract_chr_graphics import read_ines
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
gallery=json.loads((R/'default/gallery/manifest.json').read_text())['profiles']
profiles=json.loads((R/'default/realtime/manifest.json').read_text())['profiles']
supplement=json.loads((O/'missing-poses.json').read_text()) if (O/'missing-poses.json').exists() else {}

knockdowns=json.loads((O/'knockdown-poses.json').read_text())
resident_down=set(range(14))

tables=bytes(256)+(O/'tables.bin').read_bytes()
records=json.loads((O/'table_records.json').read_text())
ranges={}
for f,name,sym,typ in records['records']:
 a,n=records['symbols'][sym]
 lo,hi=ranges.get(f,(65535,0));ranges[f]=(min(lo,a),max(hi,a+n))
# The atlas resolves graphics selectors to pixels. Keep ROM CHR pointers and
# first-dispatch previews only in the host extraction/validation corpus.
preview_start,preview_size=records['symbols']['PunchOutFightGraphics_g_fight_graphics_entries']
lo,hi=ranges['PunchOutFightGraphics.c'];assert preview_start+preview_size==hi
del ranges['PunchOutFightProfile.c']
del ranges['PunchOutRefereeVM.c']
del ranges['PunchOutCombatData.c']
del ranges['PunchOutMatchSelect.c']
# Release roster always uses decoded schedulers and pre-rendered names.
del ranges['PunchOutOpponents.c']
del ranges['PunchOutTables.c']
# The release uses SPI frame gates; retain an explicit native comparison build.
if '--native-fight-vm' in sys.argv:del ranges['PunchOutFightBytecode.c']
del ranges['PunchOutFightGraphics.c'] # Atlas renderer uses no ROM graphics lookup metadata.
banks=[0,2,5,0,1,2,3,5,4,3,0,3,4,5]
schedulers=('GLASS','KAISER','HONDA1','DON1','HIPPO','TIGER','BULL1','HONDA2','SODA','BULL2','DON2','SANDMAN','MACHO','TYSON')
flash=bytearray();flashmap=[]
flash_files=() # All opponent bytecode resides in SPI RAM.
spi_files=tuple(ranges) # All gameplay constants share the resident SPI mapping.
for f,(lo,hi) in ranges.items():
 if ('Bank' not in f or f in flash_files) and f not in spi_files:
  flashmap.extend((lo,hi,len(flash)));flash+=tables[lo:hi]
flashmap.extend((0,0,0))
header=['#include <avr/pgmspace.h>','#define PO_OPPONENTS 14']
table_header=['#include <avr/pgmspace.h>']
report=[]
rom=read_ines(R/'assets/punchout.nes')
for i,p in enumerate(profiles):
 b=(R/'default/realtime'/p['file']).read_bytes(); resident=(R/f'default/resident/PO{i:02}.DAT').read_bytes()
 sq=struct.unpack_from('<I',resident,56)[0]
 mapping={}
 # Reserve only exclusive entrance/scene art; all four contact reactions
 # remain available. Knockdown state 2 shares its art with hit reactions.
 deferred=set()
 if i in (8,12):
  origins={}
  for meta in gallery[i]['poses']:origins.setdefault(meta['selector'],set()).add(meta.get('frame_code',-1))
  deferred={s for s,codes in origins.items() if codes <= {2,64,65}}

 for j,meta in enumerate(gallery[i]['poses']):
  if meta['selector'] in deferred:continue
  pose=struct.unpack_from('<H',resident,sq+j*4)[0]
  mapping.setdefault(meta['selector'],pose)
 extra=dict(supplement.get(str(i),{}));extra_ids={}
 if i in resident_down:extra.update(knockdowns[str(i)])
 for selector,entry in extra.items():
  pose=p['poses']+len(extra_ids);mapping[int(selector)]=pose;extra_ids[pose]=entry
 # Retain sprite palette indices for Flamenco: the legacy RGB gallery baked
 # his entrance colors into upper-body tiles that change palette before play.
 fight_records={}
 if i in (3,10):
  source=(R/f'default/gallery/PO{i:02}.DAT').read_bytes()
  for j,meta in enumerate(gallery[i]['poses']):
   pose=struct.unpack_from('<H',resident,sq+j*4)[0]
   fight_records.setdefault(pose,source[512+j*18944+512:512+j*18944+18656])
  fight_palette=fight_sprite_palette(rom.prg,i)
 selected=sorted(set(mapping.values()));assert len(selected)<=48, p["name"]
 oldheight=p['height'];oldymin=p['ymin'];oldwidth=p['width'];oldbase=p['ybase'];oldrange=p['yrange'];p=dict(p)
 if i in resident_down:p['width']=64
 if extra:
  bottom=max([p['ymin']+p['height']]+[e['ymin']+e['height'] for e in extra.values()]);p['ymin']=min([p['ymin']]+[e['ymin'] for e in extra.values()]);p['height']=bottom-p['ymin'];p['yrange']=(151-p['height'])//2;p['ybase']=81-p['ymin']+p['yrange']
 # Undo the gallery's centering: NES OAM Y is displayed one scanline later.
 anchor=gallery[i]['anchor_bounds']
 gallery_y=28+(176-(anchor[3]-anchor[1]))//2-anchor[1]
 p['ybase']=183-gallery_y;p['yrange']=oldrange
 h=p['height'];w=p['width'];assert h<=151,(p['name'],h)
 # Mac's neutral silhouette is centered at x=92 in the 192-pixel layer.
 anchor=gallery[i]['anchor_bounds'];neutral=next(m['bounds'] for m in gallery[i]['poses'] if m['selector']==0)
 neutral_center=(neutral[0]+neutral[2]-1)//2+(168-(anchor[2]-anchor[0]))//2-anchor[0]+4
 center_shift=92-neutral_center
 rows=[];seen={};desc=[];source_rows=[]
 # Blank first: safety row used outside the sprite's clipped bounds.
 blue=json.loads((R/'default/realtime/manifest.json').read_text())['floors'][i]
 rows=[bytes([blue])*w];seen[rows[0]]=0
 for pose in selected:
  for y in range(h):
   if pose in extra_ids:
    entry=extra_ids[pose];ey=y+p['ymin']-entry['ymin']
    x,raw=entry['rows'][ey] if 0<=ey<entry['height'] else (64,[blue]*w)
    def rgb(v):return ((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85)
    palette=resident[8:24]
    raw=bytes(blue if v==blue else min(palette[1:],key=lambda c:sum((a-b)**2 for a,b in zip(rgb(c),rgb(v)))) for v in raw)
   else:
    sy=y+p['ymin']-oldymin
    if 0<=sy<oldheight:
     a,x=struct.unpack_from('<HB',b,512+(pose*oldheight+sy)*3);raw=b[a*8:a*8+oldwidth]+bytes([blue])*(w-oldwidth)
     if pose in fight_records:
      record=fight_records[pose];values=[]
      for px in range(x,x+w):
       gx=px-4;gy=y+p['ymin']
       if 0<=gx<168 and 28<=gy<204:
        at=gy*168+gx;v=(record[at//2]>>(4 if at%2==0 else 0))&15
       else:v=0
       values.append(fight_palette[v] if v else blue)
      raw=bytes(values)
    else:x=64;raw=bytes([blue])*w
   raw+=bytes([blue])*(w-len(raw));assert len(raw)==w
   source_rows.append((raw,x+center_shift))
 # Center transparent padding for overlap packing, but never reduce the
 # original leftward travel by inventing a smaller fetch origin.
 minimum_origin=max(32,min(x for raw,x in source_rows))
 for raw,x in source_rows:
  used=[j for j,v in enumerate(raw) if v!=blue]
  if used:
   first,last=min(used),max(used)+1
   left=(w-(last-first))//2
   origin=max(minimum_origin,min(127,x+first-left))
   left=x+first-origin
   assert 0<=left and left+last-first<=w,(i,origin,left)
   raw=bytes([blue])*left+raw[first:last]+bytes([blue])*(w-left-last+first)
   x=origin
  if raw not in seen:seen[raw]=len(rows);rows.append(raw)
  desc.append((seen[raw],x))
 # Store exact RGB332 colors as two 4-bit indices per byte. The scanline
 # palette is expanded in SRAM at load time; no color quantization occurs.
 colors=[blue]+sorted(set(b''.join(rows))-{blue});assert len(colors)<=16
 palette=bytes(colors)+bytes(12-len(colors))+bytes((0,255,183,23));indices={c:n for n,c in enumerate(colors)}
 original_rows=rows
 rows=[bytes((indices[row[x]]<<4)|indices[row[x+1]] for x in range(0,w,2)) for row in rows]
 for raw,encoded in zip(original_rows,rows):
  assert bytes(palette[v] for byte in encoded for v in (byte>>4,byte&15))==raw
 # Lossless byte-aligned overlap packing. The blank row remains first.
 def overlap_pack():
  chains={j:(row,{j:0}) for j,row in enumerate(rows)}
  for overlap in range(w//2-1,0,-1):
   heads={}
   for j,(raw,_) in chains.items():heads.setdefault(raw[:overlap],[]).append(j)
   for j in list(chains):
    if j not in chains:continue
    raw,offsets=chains[j]
    k=next((k for k in heads.get(raw[-overlap:],[]) if k in chains and k!=j and k!=0),None)
    if k is not None:
     other,indices=chains.pop(k);shift=len(raw)-overlap
     offsets.update({n:at+shift for n,at in indices.items()});chains[j]=(raw+other[overlap:],offsets)
  return chains
 chains=overlap_pack()
 # Keep the blank safety row first.
 chains={0:chains[0],**{k:v for k,v in chains.items() if k}}
 out=bytearray(512);out[:512]=b[:512];out[:4]=b'PFA4';out[44:48]=bytes(4);out[48:64]=palette;out[18]=w;out[19]=int(i in resident_down);out[12:16]=bytes((h,p['ymin'],p['ybase'],p['yrange']));addresses={}
 # Clamp against all stored row origins after alignment, including padding.
 out[16:18]=struct.pack('bb',max(-28,32-min(x for _,x in desc)),min(28,120-max(x for _,x in desc)))
 for raw,offsets in chains.values():
  addresses.update({n:32768+len(out)+at for n,at in offsets.items()});out+=raw
 struct.pack_into('<H',out,10,len(selected));struct.pack_into('<I',out,24,addresses[0])
 descbase=len(out);struct.pack_into('<I',out,32,32768+descbase)
 for pose in range(len(selected)):
  raw=bytearray()
  for n,x in desc[pose*h:(pose+1)*h]:
   assert x<128
   at=addresses[n];raw+=bytes((at&255,(at>>8)&255,x|((at>>16)<<7)))
  planes=[raw[channel::3] for channel in range(3)]
  packed=b''.join(pack(bytes((v-(plane[n-1] if n else 0))&255 for n,v in enumerate(plane))) for plane in planes);assert len(packed)<=448
  struct.pack_into('<HH',out,320+pose*4,len(out)-descbase,len(packed));out+=packed
 out[21:23]=capture(i)['handoff_ram'][0x42:0x44] # Crowd phase in reserved header bytes.
 graphics_bytes=len(out)
 print(p['name'],len(selected),'poses',len(out),'graphics',flush=True)
 segments=[]
 for f,(lo,hi) in ranges.items():
  bank=re.search('Bank(\\d)',f)
  if (not bank and f not in spi_files) or f in flash_files:continue
  if bank and int(bank[1])!=banks[i]:continue
  if f==f'PunchOutBank{banks[i]}Scheduler.c':
   lo,size=records['symbols'][f'PunchOutBank{banks[i]}Scheduler_k{schedulers[i]}SchedulerRows']
   assert size==64;hi=lo+size
  if f==f'PunchOutBank{banks[i]}FrameCommands.c':
   required=[records['symbols'][symbol] for file,name,symbol,typ in records['records']
       if file==f and (name=='kFrameScriptBank' or name.startswith('k'+schedulers[i]))]
   assert required;hi=max(address+size for address,size in required)
  # These startup scans return at this fighter's first matching record.
  # Preserve every preceding row; trailing records are unreachable until
  # another fighter is loaded with its own mapping.
  if f=='PunchOutRomFacts.c':hi=lo+(i+1)*12
  if f=='PunchOutOpponentProfile.c':
   ra,_=records['symbols']['PunchOutRomFacts_kRomOpponentHeaders']
   record=tables[ra+i*12+1]
   row=next(j for j in range((hi-lo)//8) if tables[lo+j*8+1:lo+j*8+3]==bytes((banks[i],record)))
   hi=lo+(row+1)*8
  out+=bytes((-len(out))%8)
  segments.extend([lo,hi,4096+len(out)//8]);out+=tables[lo:hi]
 lo,size=records['symbols']['PunchOutFightProfile_timeline'+str(i)]
 out+=bytes((-len(out))%8)
 segments.extend([lo,lo+size,4096+len(out)//8]);out+=tables[lo:lo+size]
 lo,size=records['symbols']['PunchOutRefereeVM_refill'];lo+=i*128
 out+=bytes((-len(out))%8)
 segments.extend([lo,lo+128,4096+len(out)//8]);out+=tables[lo:lo+128]
 lo,size=records['symbols']['PunchOutCombatData_combat_data'];lo+=i*34
 out+=bytes((-len(out))%8)
 segments.extend([lo,lo+34,4096+len(out)//8]);out+=tables[lo:lo+34]
 # StartMatch reads the selected row, with Joe as its fallback. Debug cycling
 # is not linked into the playable cartridge; its table and other match rows
 # need not occupy every resident fighter's address space.
 lo,size=records['symbols']['PunchOutMatchSelect_kMatchInfo'];assert size==29*6
 for match in sorted({0,i}):
  at=lo+match*6;out+=bytes((-len(out))%8)
  segments.extend([at,at+6,4096+len(out)//8]);out+=tables[at:at+6]
 segments.extend([0,0,0])
 # Mapping metadata belongs to the current resident fighter, too.
 struct.pack_into('<I',out,28,32768+len(out));out+=struct.pack('<'+'H'*len(segments),*segments)
 struct.pack_into('<I',out,36,24576) # Common resident music lives below the atlas.
 # Ring map occupies the unused audio-sector tail instead of a fresh sector.
 struct.pack_into('<I',out,40,32768+len(out))
 out+=bytes((-len(out))%512)
 assert len(out)<=98304,(p['name'],len(out))
 struct.pack_into('<I',out,4,len(out))
 (O/f'PF{i:02}.DAT').write_bytes(out)
 ids=[selected.index(mapping[s]) if s in mapping else 255 for s in range(256)]
 out[64:320]=bytes(ids)
 (O/f'PF{i:02}.DAT').write_bytes(out)
 report.append(dict(pixel_format="indexed4",palette_colors=len(colors),resident_knockdown=i in resident_down,center_shift=center_shift,neutral_center=neutral_center+center_shift,deferred_scene_selectors=sorted(deferred),source_pose_by_selector=mapping,name=p['name'],original_poses=p['poses'],poses=len(selected),graphics_bytes=graphics_bytes,spi_bytes=len(out)))
table_header.append('static const uint8_t flash_tables[] PROGMEM={'+','.join(map(str,flash))+'};')
table_header.append('static const uint16_t flash_map[] PROGMEM={'+','.join(map(str,flashmap))+'};')

(O/'table_maps.h').write_text('\n'.join(table_header)+'\n')
(O/'pose_maps.h').write_text('\n'.join(header)+'\n')
(O/'assets-report.json').write_text(json.dumps(report,indent=2))


