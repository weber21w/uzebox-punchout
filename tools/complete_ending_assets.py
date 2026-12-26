"""Native ending page holds, palette fades and final text, using scene patches."""
from pathlib import Path
import hashlib,json,struct
from capture_ending import capture
from build_bout_intros import changes
from screen_capture import NES_RGB,rgb_to_uzebox332
R=Path(__file__).resolve().parents[1];B=R/'build/complete-ending'

def ensure_assets():
 d=capture();outputs={};reports=[]
 for i,card in enumerate(d['cards']):
  resource=27+i;old=(R/f'default/playable/SC{resource-14}.DAT').read_bytes()
  frames=[];full=card['full_palette'];original_palette=old[512:1280]
  inverse={}
  for token,value in enumerate(full):inverse.setdefault(rgb_to_uzebox332(NES_RGB[value&63]),token)
  inverse.setdefault(0,32)
  def tok(color):
   assert color in inverse,(i,color,'record glyph color');return inverse[color]
  glyphs=[]
  if old[13]:
   for code in old[16:256]:glyphs.append(bytes(tok(original_palette[c*256+code]) for c in range(3)))
  classes=set(glyphs)
  for tick,shape,actual,shade in card['frames']:
   shape=bytearray(shape[:224*240]+bytes([32])*(8*240))
   if i==11 and frames:
    # Preserve runtime W-L/KO cells while the native concluding text appears.
    for y in range(160,168):
     for x in (75,84,102,111,129,138):shape[y*240+x:y*240+x+9]=frames[0][1][y*240+x:y*240+x+9]
   triples=[bytes(shape[a:a+3]) for a in range(0,len(shape),3)]
   classes.update(triples);frames.append((tick-card['start'],bytes(shape),actual,shade))
  lookup=sorted(classes);assert len(lookup)<=256,(resource,len(lookup))
  ids={v:j for j,v in enumerate(lookup)}
  raw=bytearray(old);events=[];before_palette=before_pixels=None;verified=0
  for tick,shape,actual,shade in frames:
   colors=[rgb_to_uzebox332(NES_RGB[v&63]) for v in shade]+[0]
   palette=bytes(colors[lookup[j][c]] if j<len(lookup) else 0 for c in range(3) for j in range(256))
   pixels=bytes(ids[shape[a:a+3]] for a in range(0,len(shape),3))
   decoded=bytes(palette[c*256+v] for v in pixels for c in range(3))
   if i<11:assert decoded==actual,(resource,tick,'native ending pixels')
   else:
    ignored={y*240+x for y in range(160,168) for a in (75,84,102,111,129,138) for x in range(a,a+9)}
    assert all(a==b for n,(a,b) in enumerate(zip(decoded,actual)) if n not in ignored),(resource,tick,'native ending text')
   verified+=1
   if before_pixels is None:raw[512:1280]=palette;raw[1280:19840]=pixels
   else:
    events.append(tick)
    events.extend((32768+a,bytes(p)) for a,p in changes(before_palette,palette))
    events.extend((1280+a,bytes(p)) for a,p in changes(before_pixels,pixels))
    events.append((65535,None))
   before_palette,before_pixels=palette,pixels
  if old[13]:raw[16:256]=bytes(ids[t] for t in glyphs)
  events.extend((card['end']-card['start'],(65532 if i==11 else 65534,None)))
  commands=bytearray()
  for event in events:
   if isinstance(event,int):commands+=struct.pack('<H',event);continue
   dst,p=event;commands+=struct.pack('<H',dst)
   if p is not None:
    src=len(raw);raw+=p;commands+=struct.pack('<BH',len(p),src)
  stream=len(raw);raw+=commands+bytes(256);raw+=bytes((-len(raw))%512)
  assert len(raw)<65536,(resource,len(raw))
  struct.pack_into('<I',raw,4,len(raw));struct.pack_into('<H',raw,256,stream)
  raw[12]=0;raw[260:264]=b'END2'
  (B/f'SC{resource-14}.DAT').write_bytes(raw);outputs[resource]=bytes(raw)
  reports.append(dict(resource=resource,fields=card['end']-card['start'],states=verified,
                      bytes=len(raw),native_pixels=True,live_record_preserved=i==11))
 assert len({struct.unpack_from('<H',v,8)[0] for v in outputs.values()})==1
 (B/'assets.json').write_text(json.dumps(dict(passed=True,pages=reports,capture_fields=d['fields']),indent=2)+'\n')
 return outputs

if __name__=='__main__':ensure_assets()
