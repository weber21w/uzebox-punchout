"""Original result cards with runtime-selected ranking and clock patches in SPI RAM."""
from pathlib import Path
import json,struct
from screen_capture import Memory,CPU,render,NES_RGB,rgb_to_uzebox332
from extract_playable_audio import extract,encode
from build_bout_intros import changes
R=Path(__file__).resolve().parents[1];O=R/'default/playable'

def card(match,status):
 m=Memory();m[0x10]=16;m[1]=match if status==253 else min(match+1,13);c=CPU(m)
 c.call(0xaae5);c.call(0xab4e)
 m[6]=1;m[0]=status;m[0x3d3]=0
 m[0x30b:0x30f]=bytes((1,44,1,1));m[0x306]=0
 c.call(0xb957,maxsteps=500000)
 return m,c

def pixels(m):
 return bytes(rgb_to_uzebox332(NES_RGB[v]) for v in render(m))+bytes(240*8)

def build(output=None):
 out=Path(output) if output is not None else O
 out.mkdir(parents=True,exist_ok=True)
 scenes=json.loads((O/'scenes.json').read_text())
 from capture_bout_intros import capture_native
 for resource,status in ((15,252),(16,250),(17,254),(18,253)):
  variants=[pixels(card(i,status)[0]) for i in range(14)]
  m,c=card(0,status);base=variants[0];glyphs=[]
  slots=[[(0x218d,d+1)] for d in range(10)]
  slots += [[(0x218f,d//10+1),(0x2190,d%10+1)] for d in range(60)]
  slots += [[(0x2192,d//10+1),(0x2193,d%10+1)] for d in (0,25,48,61,82,97,99)]
  slots += [[(0x2196,d+1)] for d in range(4)]
  for writes in slots:
   old=[(a,m.ppu[a]) for a,v in writes]
   for a,v in writes:m.ppu[a]=v
   glyphs.append(pixels(m))
   for a,v in old:m.ppu[a]=v
  c.call(0xbfd1);c.call(0xc24a);prompt=pixels(m)
  all_frames=variants+glyphs+[prompt];triples=[];ids={}
  def pack(frame):
   out=bytearray()
   for at in range(0,len(frame),3):
    t=frame[at:at+3]
    if t not in ids:ids[t]=len(triples);triples.append(t)
    assert len(triples)<=256
    out.append(ids[t])
   return bytes(out)
  packed=[pack(f) for f in all_frames];palette=bytearray(768)
  for i,t in enumerate(triples):
   for ch in range(3):palette[ch*256+i]=t[ch]
  raw=bytearray(512)+palette+packed[0];raw+=bytes((-len(raw))%512)
  song=7 if resource==18 else 6
  audio=len(raw);states,loop=extract(song)
  raw+=struct.pack('<5H',10,0,0,0,0)+encode(states,loop)+bytes(17)
  # Independent patches all use the same base. Digits occupy disjoint tiles;
  # expansion includes the original glove sprite, preserving sprite priority.
  def patch(frame):
   pieces=list(changes(packed[0],frame));commands=bytearray()
   for at,payload in pieces:
    source=len(raw);raw.extend(payload)
    commands.extend(struct.pack('<HBH',1280+at,len(payload),source))
   start=len(raw);raw.extend(commands+b'\0\0\0\0\0');return start
  for i,frame in enumerate(packed[:-1]):struct.pack_into('<H',raw,272+2*i,patch(frame))
  # The original adds PUSH START after its 64-field result hold ($ADD1).
  pieces=list(changes(packed[0],packed[-1]));commands=bytearray(struct.pack('<H',64))
  for at,payload in pieces:
   source=len(raw);raw.extend(payload);commands.extend(struct.pack('<HBH',1280+at,len(payload),source))
  commands+=struct.pack('<H',65532)
  stream=len(raw);raw+=commands+bytes(256);raw+=bytes((-len(raw))%512)
  assert len(raw)<65536
  raw[:4]=b'PSC2';struct.pack_into('<I',raw,4,len(raw));struct.pack_into('<HBB',raw,8,audio,3 if resource==18 else 2,song)
  struct.pack_into('<H',raw,256,stream);raw[260:264]=b'RES1'
  # $ACBF-$ACCF uses the previous ranking, not the rank after promotion.
  for match in range(14):
   prior=capture_native(match)['handoff_ram'][9]
   raw[464+match]=5 if not(status&1) and not(prior&15) else 1
  (out/f'SC{resource-14}.DAT').write_bytes(raw)
  e=scenes[resource-14];e.update(bytes=len(raw),triples=len(triples),audio=audio,animation_frames=1,result_format='RES1',start_hold=64)
  print(e['name'],len(raw),len(triples),flush=True)
 (out/'scenes.json').write_text(json.dumps(scenes,indent=2))

if __name__=='__main__':build()
