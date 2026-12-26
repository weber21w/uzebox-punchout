"""Overlay knockdown graphics; retain each fight's SPI tables, audio and ring map."""
from pathlib import Path
import json,struct
from pose_codec import pack
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
def build():
 source=json.loads((O/'knockdown-poses.json').read_text());reports=json.loads((O/'assets-report.json').read_text());result=[]
 for i in range(14):
  normal=(O/f'PF{i:02}.DAT').read_bytes();entries=source[str(i)];sels=sorted(map(int,entries));blue=(216 if i<3 else 40 if i<7 else 160 if i<13 else 186)
  ymin=min(v['ymin'] for v in entries.values());bottom=max(v['ymin']+v['height'] for v in entries.values());h=bottom-ymin;assert h<=151
  shift=reports[i]['center_shift'];out=bytearray(normal[:512]);out[:4]=b'PFA2';out[64:320]=bytes([255])*256;out[18]=64
  out[12:16]=bytes((h,ymin,normal[14]+normal[13]-ymin,normal[15]));struct.pack_into('<H',out,10,len(sels))
  rows={bytes([blue])*64:512};out+=bytes([blue])*64;struct.pack_into('<I',out,24,512);descs=[];xs=[]
  palette=(R/f'default/resident/PO{i:02}.DAT').read_bytes()[8:24]
  def rgb(v):return ((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85)
  def color(v):return blue if v==blue else min(palette[1:],key=lambda c:sum((a-b)**2 for a,b in zip(rgb(c),rgb(v))))
  for sel in sels:
   entry=entries[str(sel)];desc=bytearray();out[64+sel]=len(descs)
   for y in range(ymin,bottom):
    ey=y-entry['ymin'];x,raw=entry['rows'][ey] if 0<=ey<entry['height'] else (64,[blue]*64);raw=bytes(map(color,raw));x+=shift;xs.append(x)
    if raw not in rows:rows[raw]=len(out);out+=raw
    address=rows[raw];assert 0<=x<128
    desc+=bytes((address&255,address>>8,x))
   planes=[desc[c::3] for c in range(3)];encoded=b''.join(pack(bytes((v-(a[n-1] if n else 0))&255 for n,v in enumerate(a))) for a in planes);assert len(encoded)<=464
   descs.append(encoded)
  start=len(out);struct.pack_into('<I',out,32,start)
  for n,encoded in enumerate(descs):struct.pack_into('<HH',out,320+n*4,len(out)-start,len(encoded));out+=encoded
  out[16:18]=struct.pack('bb',max(-100,32-min(xs)),min(100,120-max(xs)))
  out+=bytes((-len(out))%512);assert len(out)<=reports[i]['graphics_bytes'],(i,len(out),reports[i]['graphics_bytes'])
  struct.pack_into('<I',out,4,len(out));(O/f'KD{i:02}.DAT').write_bytes(out)
  result.append(dict(match=i,bytes=len(out),selectors=sels,height=h,retained_tables_audio=True));print(result[-1],flush=True)
 (O/'knockdown-assets.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':build()
