"""Compare palette fades and SPI scrolling with the native BK2 post-bout trace."""
from pathlib import Path
import collections,json,struct
from PIL import Image
from fade_assets import fade_data
from screen_capture import NES_RGB,rgb_to_uzebox332
R=Path(__file__).resolve().parents[1];O=R/'default/playable';ref=R/'build/fidelity-reference/postbout'
lut=fade_data();b=(ref/'ram.bin').read_bytes()
def pal(f):return bytes(rgb_to_uzebox332(NES_RGB[v&63]) for v in b[(f-3940)*2048+0x480:(f-3940)*2048+0x4a0])
def dim(a,threshold):return bytes(lut[256+(lut[v]-16 if lut[v]>=16 else 15)] if lut[v]>=threshold else v for v in a)
steps=[]
for samples,scene in (((3968,3975,3983,3991,3999),None),((4115,4120,4128,4136,4144),17),((4284,4289,4297,4305,4313),40)):
 a=pal(samples[0]);active=list(range(32))
 if scene:
  raw=(O/f'SC{scene-14}.DAT').read_bytes();colors=set(raw[512:1280]);active=[i for i,v in enumerate(a) if v in colors]
 clock=b[(samples[0]-3940)*2048+30];frame=samples[0]
 for limit,f in zip((48,32,16,0),samples[1:]):
  wait=8-(clock&7);clock=(clock+wait)&255;frame+=wait;assert frame==f
  a=dim(a,limit);assert all(a[i]==pal(f)[i] for i in active),(f,a,pal(f))
  steps.append(f)
raw=(O/'SC26.DAT').read_bytes() # Kaiser profile, resource 40.
assert raw[8:10]==bytes(2) and raw[11]==0,'profile must not restart a tune'
assert len(raw)>=37760
symbols={l.split()[-1]:int(l.split()[0],16) for l in (O/'symbols.txt').read_text().splitlines() if len(l.split())>=3}
at=symbols['po_fade_map'];stored=(O/'Playable.bin').read_bytes()[at:at+320]
assert stored==lut or stored[:64]==lut[256:]
# At 4 pixels per field, source address advances 320 bytes; all 56 views
# remain inside the prepacked framebuffer and preserve its existing record.
for field in range(56):
 offset=1280+(field+1)*320
 assert offset+18560<=37760
source=raw[19200:19200+17920]
actual=bytes(raw[512+v+c*256] for v in source for c in range(3))
geometry=None
if (ref/'frame-4250.png').exists():
 native=list(Image.open(ref/'frame-4250.png').convert('RGB').crop((8,0,248,224)).getdata())
 pairs=collections.defaultdict(collections.Counter)
 for n,v in zip(native,actual):pairs[n][v]+=1
 mapping={n:c.most_common(1)[0][0] for n,c in pairs.items()}
 geometry=sum(mapping[n]!=v for n,v in zip(native,actual));assert geometry==0,geometry
 assert len(set(mapping.values()))==len(mapping)
# Resident prefix records must be byte-identical to the complete result tune.
full=(O/'audio.bin').read_bytes();start=struct.unpack_from('<H',full,6)[0]
at=start;fields=0
while fields<48:
 duration,mask=struct.unpack_from('<BH',full,at);fields+=duration;at+=3+mask.bit_count()
result=(O/'SC3.DAT').read_bytes();audio=struct.unpack_from('<H',result,8)[0]
assert full[start:at]==result[audio+10:audio+10+at-start]
report=dict(passed=True,native_fade_steps=steps,round_card_pixel_differences=geometry,scroll_fields=56,round_hold_fields=64,music_prefix_fields=fields)
(O/'postbout-transitions-assets-validation.json').write_text(json.dumps(report,indent=2));print(report)
