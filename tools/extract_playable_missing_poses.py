"""Extract omitted selectors in their original persistent animation context."""
from pathlib import Path
import sys
import json
from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import read_headers,make_memory,call_dispatch_routine,le16
from build_sd_gallery import compose
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
R=Path(__file__).resolve().parents[1];O=R/'default/playable';rom=read_ines(R/'assets/punchout.nes')
gallery=json.loads((R/'default/gallery/manifest.json').read_text())['profiles']
profiles=json.loads((R/'default/realtime/manifest.json').read_text())['profiles']
knockdown='--knockdown' in sys.argv
needs=({i:set(([34,36,38,50,52] if i in (0,3,10) else [30,48,52] if i in (1,5) else [38,40,48] if i==4 else [48,50,52] if i in (8,12) else [36,48,50,52] if i in (6,9,11) else [34,48,50,52])) for i in range(14)} if knockdown else {1:{70},2:{26,200,202},7:{200,202},5:{26,62,70,72},6:{26,74},9:{26,74},8:{80},12:{26,72}});result={}
if knockdown:
 for i in needs:
  if i!=4:needs[i].update({54,128,192,194,196}|({56} if i not in (2,7,13) else set()))
from PIL import Image
from fight_sprite_palette import fight_sprite_palette
for h in read_headers(rom.prg)[:14]:
 if h.raw_match not in needs:continue
 wanted=needs[h.raw_match];found={}
 known={p['selector'] for p in gallery[h.raw_match]['poses']}
 if knockdown:
  known.update(map(int,json.loads((O/'missing-poses.json').read_text()).get(str(h.raw_match),{})))
 pal=fight_sprite_palette(rom.prg,h.raw_match)
 # Fatal normal punches take their hand/height reaction before falling.
 # State 2 alone covers the star/right fall, not the opposite-hand artwork.
 for code,outcome in ((c,o) for c in ((2,13,14,15,16) if knockdown else range(1,28)) for o in ((3,) if knockdown else (3,2))):
  m=make_memory(rom.prg,h);m[0xA0]=128;m[0xA1]=0;call_dispatch_routine(m,0xC890)
  ptr=le16(m,le16(m,0x8002+h.matchup)+code*2)
  if not 0x8000<=ptr<0xA000:continue
  m[0x90]=code;m[0x94]=ptr&255;m[0x95]=ptr>>8;m[0xB0]=135;m[0xB1]=182;m[0x581]=12
  if knockdown:m[5]=1
  if knockdown or h.raw_match in (2,7):m[0x91]=128;m[0x92]=1
  if not knockdown and h.raw_match in (2,7):m[0x50]=0x0B;m[0x51]=0x81;m[0x343]=0x80 # Pending star selects the native hurt/shimmer branch.
  seen=set()
  for step in range(650 if knockdown else 180):
   if knockdown and step==300:m[0xBB]=3
   if knockdown and step==550:m[0xBB]=5
   if not knockdown:
    key=bytes(m[0x90:0xA0])+bytes(m[0xB4:0xBA])
    if key in seen:break
    seen.add(key)
    if m[0x98]&128:m[0x98]=outcome
   try:
    call_dispatch_routine(m,0xc4e7 if knockdown or h.raw_match in (2,7) else 0xC550,30000)
    if m[0xA0]:call_dispatch_routine(m,0xC890,300000)
   except Exception as exc:
    if h.body_bank==4:print('dispatch error',h.raw_match,code,step,m[0xA1],str(exc))
    break
   sel=m[0xA1]
   if (sel in wanted or (knockdown and sel not in known)) and sel not in found:
    try:im,bounds=compose(rom,m,gallery[h.raw_match]['anchor_bounds'],y_wrap_bias=192)
    except Exception as exc:
     print('compose error',h.raw_match,code,step,sel,str(exc));continue
    if not any(im.tobytes()):continue
    # The resident renderer shifts by -20; realtime adds a 24-pixel margin.
    p=dict(profiles[h.raw_match]);p['width']=64 if knockdown else p['width'];blue=json.loads((R/'default/realtime/manifest.json').read_text())['floors'][h.raw_match]
    anchor=gallery[h.raw_match]['anchor_bounds'];oy=28+(176-(anchor[3]-anchor[1]))//2-anchor[1]
    ymin=min(p['ymin'],bounds[1]+oy);height=max(p['ymin']+p['height'],bounds[3]+oy)-ymin
    rows=[]
    for y in range(ymin,ymin+height):
     vals=list(im.crop((0,y,168,y+1)).tobytes());used=[x+4 for x,v in enumerate(vals) if v]
     x=min(used) if used else 64
     if used and max(used)-x+1>p['width']:
      print('width error',h.raw_match,code,step,sel,max(used)-x+1);break
     row=[pal[vals[px-4]] if 4<=px<172 and vals[px-4] else blue for px in range(x,x+p['width'])]
     rows.append([x,row])
    else:
     found[sel]=dict(code=code,step=step,rows=rows,bounds=bounds,ymin=ymin,height=height)
     rgb=Image.new('RGB',im.size);rgb.putdata([((pal[v]&7)*255//7,((pal[v]>>3)&7)*255//7,(pal[v]>>6)*85) if v else (20,30,50) for v in im.tobytes()]);rgb.resize((336,432)).save(O/f'pose-{h.raw_match}-{sel}.png')
   if not knockdown and m[0x90]&128:break
 assert wanted<=found.keys(),(h.opponent,'missing contact art',wanted-found.keys())
 result[h.raw_match]=found;print(h.opponent,{k:(v['code'],v['step'],v['bounds']) for k,v in found.items()})
(O/('knockdown-poses.json' if knockdown else 'missing-poses.json')).write_text(json.dumps(result))
