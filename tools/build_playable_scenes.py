"""Lossless RGB triplet dictionaries: 80 SPI bytes per 240-pixel row."""
from pathlib import Path
import struct,json
from PIL import Image
R=Path(__file__).resolve().parents[1];O=R/'default/playable';S=R/'default/screens'
rom=(R/'assets/punchout.nes').read_bytes();chr=rom[131088:]
def label(b,text,y,color=255,background=0,x=None):
 if x is None:x=(240-len(text)*9)//2
 for ch in text:
  tile=ord(ch)-65+11 if 'A'<=ch<='Z' else int(ch)+1 if ch.isdigit() else 255
  for dy in range(8):
   bits=(126 if dy==3 else 0) if ch=="-" else (24 if dy in (2,5) else 0) if ch==":" else chr[tile*16+dy]|chr[tile*16+dy+8]
   for dx in range(9):b[(y+dy)*240+x+dx]=color if dx<8 and bits&(128>>dx) else background
  x+=9
names=('GLASS JOE','VON KAISER','PISTON HONDA 1','DON FLAMENCO 1','KING HIPPO','GREAT TIGER','BALD BULL 1','PISTON HONDA 2','SODA POPINSKI','BALD BULL 2','DON FLAMENCO 2','MR SANDMAN','SUPER MACHO MAN','MIKE TYSON')

from screen_capture import Memory,CPU,render,profile_pixels,NES_RGB,rgb_to_uzebox332
from extract_playable_audio import extract,encode
scenes=[];music={}
def tune(song):
 if song not in music:
  states,loop=extract(song);data=encode(states,loop)
  music[song]=struct.pack('<5H',10,0,0,0,0)+data+bytes(17)
 return music[song]
def pack(name,b,next_scene,song=0,menu=b'',resource=None,animation=None,scroll=b''):
 resource=14+len(scenes) if resource is None else resource
 assert resource==14+len(scenes) or 110<=resource<=112
 b=bytearray(b);assert len(b)==240*224
 stat_y=104 if name.startswith('profile-') else 160 if name=='ending-11' else 208 if name.startswith('champion-') else 0
 stat_x=9 if name.startswith('profile-') else 75
 if name=='newspaper':
  b[192*240:224*240]=bytes([b[190*240]])*(32*240)
  label(b,'PRESS START',208,background=b[190*240])
 if name.startswith('champion-'):
  b[72*240:96*240]=bytes([b[0]])*(24*240)
  label(b,'CIRCUIT CHAMPION',80,background=b[0])
 if stat_y:
  for y in range(stat_y,stat_y+8):
   left,right=(0,108) if name.startswith('profile-') else (0,240)
   b[y*240+left:y*240+right]=bytes([b[0]])*(right-left)
  label(b,'00-00 00KO',stat_y,background=b[0],x=stat_x)
 glyphs=bytearray()
 if stat_y:
  for digit in range(10):
   row=bytearray([b[0]])*(240*8);label(row,str(digit),0,background=b[0],x=0)
   for y in range(8):glyphs+=row[y*240:y*240+9]
 b+=bytes(240*8);source=b+menu+glyphs
 animation=animation or []
 normalized=[]
 for time,frame in animation:
  frame=bytearray(frame)+bytes(240*8)
  if stat_y:
   for y in range(stat_y,stat_y+8):frame[y*240+left:y*240+right]=b[y*240+left:y*240+right]
  normalized.append((time,frame))
 source+=b''.join(frame for _,frame in normalized)+scroll
 triples=[];ids={};pixels=bytearray()
 for at in range(0,len(source),3):
  t=bytes(source[at:at+3])
  if t not in ids:ids[t]=len(triples);triples.append(t)
  assert len(triples)<=256,(name,len(triples))
  pixels.append(ids[t])
 palette=bytearray(768)
 for j,t in enumerate(triples):
  for channel in range(3):palette[channel*256+j]=t[channel]
 raw=bytearray(512)+palette+pixels[:18560]
 if scroll:raw+=pixels[-len(scroll)//3:]
 raw+=bytes((-len(raw))%512)
 if menu:raw+=pixels[18560:18560+len(menu)//3];raw+=bytes((-len(raw))%512)
 audio=len(raw) if song else 0
 if song:raw+=tune(song);raw+=bytes((-len(raw))%512)
 assert len(raw)<65536
 raw[:4]=b'PSC2';struct.pack_into('<I',raw,4,len(raw));struct.pack_into('<HBB',raw,8,audio,next_scene,song)
 if stat_y:
  raw[13]=stat_y;raw[14]=stat_x//3;raw[16:256]=pixels[(len(b)+len(menu))//3:(len(b)+len(menu))//3+240]
 raw[12]=8 if name=='intro' else 10 if name=='ending-00' else 4 if name.startswith('ending-') and name!='ending-11' else 0
 assert bytes(palette[c*256+v] for v in pixels for c in range(3))==source
 if normalized:
  from pack_scene_loop import append_loop
  old=pixels[:18560];frames=[];at=(len(b)+len(menu)+len(glyphs))//3
  for time,frame in normalized:
   now=pixels[at:at+18560];at+=18560;frames.append((time,now))
  raw=append_loop(raw,old,frames)
 (O/f'SC{resource-14}.DAT').write_bytes(raw)
 im=Image.new('RGB',(240,232));im.putdata([((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85) for v in b]);im.save(O/f'scene-{name}.png')
 scenes.append(dict(name=name,resource=resource,bytes=len(raw),triples=len(triples),next=next_scene,song=song,audio=audio,animation_frames=len(normalized)))
def setup(entry,match=0,round=1,kind=0):
 m=Memory();m[0x10]=16;m[1]=match;c=CPU(m);c.call(0xaae5);c.call(0xab4e)
 m[6]=round;m[0x3d3]=kind;m[0]=0xfe
 if entry==0xba74:m[8]=m[9] # ROM selects the training variant during setup.
 c.call(entry,maxsteps=500000)
 return m,c
def rgb(m):return bytes(rgb_to_uzebox332(NES_RGB[v]) for v in render(m))
def original(name,entry,next_scene,song,match=0,round=1,kind=0):
 m,c=setup(entry,match,round,kind);pack(name,rgb(m),next_scene,song)
# Transition values below 14 are commands: fight, resume, win, retry.
b=bytearray((S/'title_new.rgb332').read_bytes());b[128*240:224*240]=bytes(96*240)
label(b,'SELECT FIGHT',128);label(b,'01 GLASS JOE',152);label(b,'LAG COMP: 0',168);label(b,'UP DOWN ADJUST LAG',192)
menu=bytearray()
for fight,name in enumerate(names):
 row=bytearray(240*8);label(row,f'{fight+1:02} {name}',0);menu+=row
for lag in range(10):
 row=bytearray(240*8);label(row,f'LAG COMP: {lag}',0);menu+=row
pack('title',b,113,12,menu)
def animated_oam(m,c,draw,fields=480):
 # Match the profile exporter: original OAM interpreter, sampled every four
 # fields. Cache visible state rather than the invisible timer records.
 first=draw(m);last=first;frames=[];cache={}
 for tick in range(1,fields+1):
  m[0x1e]=tick&255;c.call(0xbe1a)
  if tick%4:continue
  key=bytes(m[0x480:0x4a0])+bytes(m.banks)+bytes([m[0xa9]])+b''.join(bytes(m[a:a+4]) for a in range(0x200,0x300,4) if m[a]<232)
  if key not in cache:cache[key]=draw(m)
  frame=cache[key]
  if frame!=last:frames.append((tick,frame));last=frame
 frames.append((fields+4,first))
 return first,frames

for name,caption in [('win-tko','TKO'),('win-decision','DECISION')]:
 b=bytearray((S/'win_ko_sprites.rgb332').read_bytes());label(b,'YOU WIN',32,background=b[0]);label(b,caption,48,background=b[0]);label(b,'PRESS START',160,background=b[0]);pack(name,b,2,6)
for name,source,text,next_scene,song in [('win','win_ko_sprites','YOU WIN',2,6),('loss','loss_sprites','YOU LOSE',3,7)]:
 b=bytearray((S/f'{source}.rgb332').read_bytes());label(b,text,40,background=b[0]);label(b,'PRESS START',160,background=b[0]);label(b,'SELECT FOR TITLE',192,background=b[0]);pack(name,b,next_scene,song)
for name,match,next_scene in [('minor',2,22),('major',6,23),('world',12,24)]:
 # Result setup describes the new circuit after promotion.
 m,c=setup(0xb957,match+1,kind=2);pack('champion-'+name,rgb(m),next_scene,5)
for name,match in [('minor',2),('major',6)]:
 m,c=setup(0xba74,match)
 first,animation=animated_oam(m,c,rgb)
 pack('training-'+name,first,5,26,animation=animation)
original('newspaper',0xb8ff,25,4,13)
original('dream',0xb88a,5,14,13)
original('gameover',0xb8c1,14,9)
# Execute the original ending order, stopping at each fully initialized card.
m=Memory();m[0x10]=16;c=CPU(m);c.call(0xaa6e)
m[0xbf7e]=0x60 # host only: skip interrupt-driven fade waits
c.pc=0xb757;c.depth=0;cards=[]
for tick in range(400000):
 if c.pc in (0xb789,0xb7e5,0xb856):
  cards.append(rgb(m))
  if c.pc==0xb856:break
 if not c.step():raise AssertionError('ending returned early')
assert len(cards)==12
# Complete the final original text script with its PPU transfer handshake.
m[0x4b0]=0xf5
for tick in range(4000):
 c.call(0xbe09,maxsteps=50000)
 if m[0x410]&128:c.call(0xc24a,maxsteps=50000)
 if not m[0x4b0]:break
else:raise AssertionError('ending text did not finish')
cards[-1]=rgb(m)
for i,b in enumerate(cards):pack(f'ending-{i:02}',b,28+i if i<11 else 14,1)
for round in (1,2,3):
 for match in range(14):
  m,c=setup(0xbae3,match,round)
  c.call(0xbbaa if round==1 else 0xbbc3)
  if round>1:
   # FA clears quote columns using vertical PPU transfers. Preserve the
   # MMC2 latch tiles surrounding the text by executing the original clear.
   for message in (0x4be,0x4bf):
    m[0x4b0]=m[message]
    for tick in range(4000):
     c.call(0xbe09)
     if m[0x410]&128:
      mode=m[0x10];m[0x10]|=4;c.call(0xc24a);m[0x10]=mode
     if not m[0x4b0]:break
    else:raise AssertionError(('unfinished quote',match,round,message))
  scroll=b''
  if round==1:
   m[0x20]=224
   saved=bytes(m[0x200:0x300])
   for at in range(0x200,0x300,4):m[at]=248
   lower=rgb(m);m[0x20]=0;m[0x200:0x300]=saved
   assert not any(lower[:8*240])
   scroll=lower[8*240:]+bytes(8*240)
  if round==1:
   c.call(0xbff2);m[0x10]|=4;c.call(0xc24a)
  first=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in profile_pixels(m))
  # Record a bounded presentation loop from the ROM's original OAM animator.
  # Cache by visible sprites: invisible control records change every tick.
  animation=[];last=first;cache={}
  for tick in range(1,481):
   m[0x1e]=tick&255;c.call(0xbe1a)
   if tick%4==0:
    key=bytes(m[0x480:0x4a0])+bytes(m.banks)+bytes([m[0xa9]])+b''.join(bytes(m[a:a+4]) for a in range(0x200,0x300,4) if m[a]<232)
    if key not in cache:cache[key]=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in profile_pixels(m))
    frame=cache[key]
    if frame!=last:animation.append((tick,frame));last=frame
  animation.append((484,first))
  print('Animated profile',match,round,len(animation),'frames',flush=True)
  pack(f'profile-{match:02}-round{round}',first,6 if round==1 else 1,0,animation=animation,scroll=scroll)
original('intro',0xb6a1,14,2)
assert len(scenes)==68,len(scenes)
(O/'scenes.json').write_text(json.dumps(scenes,indent=2));print('Scenes',len(scenes),'SD bytes',sum(s['bytes'] for s in scenes),flush=True)

# Extra presentation resources follow the existing 96..109 knockdown overlays.
cards=[]
for match in (2,6,12):
 m,c=setup(0xb957,match,kind=1)
 for y in range(1,4):m[0x6bf+y]=m[0xa1ba+y]
 for tick in range(500):
  c.call(0xbdb1)
  if m[0x15]:break
 else:raise AssertionError('title-bout scroll did not finish')
 # Result sprites have left with the preceding result card.
 for at in range(0x200,0x300,4):m[at]=248
 pack('title-bout-'+str(match),rgb(m),7,8,resource=110+len(cards))
 card=scenes.pop();path=O/f"SC{card['resource']-14}.DAT"
 raw=bytearray(path.read_bytes());raw[12]=2;path.write_bytes(raw)
 cards.append(card)
(O/'title-bouts.json').write_text(json.dumps(cards,indent=2))
