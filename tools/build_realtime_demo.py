"""Deduplicated 64-byte SPI rows for every POR3 opponent; shared ring/Mac flash."""
import json,struct,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[1];O=R/'default/realtime';O.mkdir(exist_ok=True)
from generate_wide_background import build as build_wide
floors=build_wide(R)
W,H=192,216;KEY=1

def layer(b,offset,rect,index):
 atlas=struct.unpack_from('<I',b,40)[0];x,y,w,h=rect;out=bytearray(W*H)
 for j in range(h):
  for i in range(w):
   t=struct.unpack_from('<H',b,offset+2*(index*w*h+j*w+i))[0]
   for py in range(8):
    for px in range(8):out[((y+j)*8+py)*W+24+(x+i)*8+px]=(b[atlas+t*32+py*4+px//2]>>(4 if px%2==0 else 0))&15
 return out

b=(R/'default/resident/PO00.DAT').read_bytes();pal=b[8:24];assert KEY not in pal
_,bm,_,mm,_=struct.unpack_from('<5I',b,40)
base=layer(b,bm,(0,0,21,27),0);left=struct.unpack_from('<I',b,96)[0]
for y in range(H):
 for x in range(24):base[y*W+x]=(b[left+b[101+y//8]*96+y%8*12+x//2]>>(4 if x%2==0 else 0))&15
blue=pal[base[100*W]];assert all(pal[v]==blue for v in base[80*W:])
bg_rows=[];bg_data=bytearray();seen={}
for y in range(80):
 row=bytes(pal[v] for v in base[y*W:(y+1)*W])
 if row not in seen:seen[row]=len(bg_data);bg_data.extend(row)
 bg_rows.append(seen[row])
mac_data=bytearray();mac_offsets=[];mac_xs=[];seen={}
for f in (0,1,2,3,5,6,7,8,9):
 p=layer(b,mm,b[36:40],f)
 for y in range(136,216):
  row=p[y*W:(y+1)*W];used=[x for x,v in enumerate(row) if v];x=min(used) if used else 72
  assert not used or max(used)-x+1<=24
  raw=bytes(pal[v] if v else KEY for v in row[x:x+24])
  if raw not in seen:seen[raw]=len(mac_data);mac_data.extend(raw)
  mac_offsets.append(seen[raw]);mac_xs.append(x)
blank=len(mac_data);mac_data.extend(bytes([KEY])*24)
profiles=[]
for profile in json.loads((R/'default/resident/manifest.json').read_text())['profiles']:
 blue=floors[len(profiles)]
 b=(R/'default/resident'/profile['file']).read_bytes();assert b[:4]==b'POR3'
 pal=b[8:24]
 _,_,em,_,sq=struct.unpack_from('<5I',b,40);nseq,nposes=struct.unpack_from('<2H',b,24)
 sprites=[layer(b,em,b[32:36],f) for f in range(nposes)]
 occupied=[y for p in sprites for y in range(H) if any(p[y*W:(y+1)*W])]
 ymin,ymax=min(occupied),max(occupied);height=ymax-ymin+1
 assert height<=151
 bounds=[min(x for x,v in enumerate(p[y*W:(y+1)*W]) if v) for p in sprites for y in range(ymin,ymax+1) if any(p[y*W:(y+1)*W])]
 xmin,xmax=min(bounds),max(bounds)
 dxlo=max(-28,32-xmin);dxhi=min(28,120-xmax);assert dxhi>dxlo
 yrange=(151-height)//2;ybase=81-ymin+yrange
 maxwidth=max(max(x for x,v in enumerate(p[y*W:(y+1)*W]) if v)-min(x for x,v in enumerate(p[y*W:(y+1)*W]) if v)+1 for p in sprites for y in range(ymin,ymax+1) if any(p[y*W:(y+1)*W]))
 width=56 if maxwidth<=56 else 64
 rows=[bytes([blue])*width];seen={rows[0]:0};descs=[]
 for p in sprites:
  for y in range(ymin,ymax+1):
   row=p[y*W:(y+1)*W];used=[x for x,v in enumerate(row) if v];x=min(used) if used else xmin
   assert not used or max(used)-x+1<=64
   raw=bytes(pal[v] if v else blue for v in row[x:x+width]);assert len(raw)==width
   if raw not in seen:seen[raw]=len(rows);rows.append(raw)
   descs.append((seen[raw],x))
 seq=b''.join(bytes(struct.unpack_from('<HBB',b,sq+i*4)[:2]) for i in range(nseq))
 seqaddr=512+len(descs)*3;rowsaddr=(seqaddr+len(seq)+63)&~63
 payload=bytearray(rowsaddr)
 for i,(idx,x) in enumerate(descs):struct.pack_into('<HB',payload,512+i*3,(rowsaddr+idx*width)//8,x)
 payload[seqaddr:seqaddr+len(seq)]=seq
 payload.extend(b''.join(rows));payload.extend(bytes(8));payload.extend(bytes((-len(payload))%512));assert len(payload)<=131072,(profile['name'],len(payload))
 payload[:4]=b'PRT2';payload[18]=width;struct.pack_into('<IHHBBBBbb',payload,4,len(payload),nseq,nposes,height,ymin,ybase,yrange,dxlo,dxhi)
 struct.pack_into('<II',payload,20,seqaddr,rowsaddr)
 filename=f'RT{len(profiles):02d}.DAT';(O/filename).write_bytes(payload)
 entry={'name':profile['name'],'file':filename,'bytes':len(payload),'poses':nposes,'steps':nseq,'height':height,'ymin':ymin,'ybase':ybase,'yrange':yrange,'xrange':[dxlo,dxhi],'width':width,'unique_rows':len(rows),'sha256':hashlib.sha256(payload).hexdigest()};profiles.append(entry);print(entry)
header=['/* Generated realtime gallery assets. */','#include <avr/pgmspace.h>',f'#define PO_BLUE {blue}',f'#define PO_MAC_BLANK {blank//24}',f'#define PO_OPPONENTS {len(profiles)}','extern const uint16_t po_mac_functions[] PROGMEM;']
header += [f'#define PO_MAC_XMIN {32-min(mac_xs)}',f'#define PO_MAC_XMAX {160-max(mac_xs)}']
def array(name,values,kind='uint8_t'):header.append(f'const {kind} {name}[] PROGMEM={{'+','.join(str(v) for v in values)+'};')
array('po_mac_rows',[v//24 for v in mac_offsets],'uint16_t');array('po_mac_xs',mac_xs)
code=['/* Generated fixed-time transparent Mac row blitters: 80 clocks including RET. */','.section .progmem.data','.global po_mac_functions','po_mac_functions:']
for i in range(len(mac_data)//24):code.append(f' .word pm(po_mac_row_{i})')
code.append('.section .text')
for i in range(len(mac_data)//24):
 code.append(f'po_mac_row_{i}:');cycles=0;last=None
 for x,c in enumerate(mac_data[i*24:(i+1)*24]):
  if c==KEY:continue
  if c!=last:code.append(f' ldi r20,{c}');cycles+=1;last=c
  code.append(f' std Y+{x},r20');cycles+=2
 assert cycles<=76
 code.extend([f' WAIT r20,{76-cycles}',' ret'])
(R/'src/RealtimeMode/mac_rows.inc').write_text('\n'.join(code)+'\n')
(O/'assets.h').write_text('\n'.join(header)+'\n')
(O/'manifest.json').write_text(json.dumps({'format':'PRT2','blue':floors[0],'floors':floors,'profiles':profiles},indent=2)+'\n')

