"""Compare every compact entrance frame with the original resource stream."""
import hashlib,json,struct,os
from itertools import zip_longest
from pathlib import Path
from compact_bout_intros import packed_length
from resident_lz import unpack
R=Path(__file__).resolve().parents[1];O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/training-runtime'))
def frames(raw):
 at=struct.unpack_from('<H',raw,256)[0];size=struct.unpack_from('<H',raw,270)[0]*256
 stream=unpack(raw[at:at+packed_length(raw[at:],size)],size)
 palette=bytearray(raw[512:1280]);pixels=bytearray(raw[1280:19840]);pos=0
 yield 0,bytes(palette),bytes(pixels)
 while True:
  tick=struct.unpack_from('<H',stream,pos)[0];pos+=2
  if stream[pos]==255:
   yield tick,None,None
   return
  previous=0
  while stream[pos]:
   n,delta=struct.unpack_from('<BH',stream,pos);pos+=3;dst=(previous+delta)&65535;previous=dst+n
   value=stream[pos:pos+n];pos+=n
   if dst&32768:palette[dst&32767:(dst&32767)+n]=value
   else:pixels[dst-1280:dst-1280+n]=value
  pos+=1
  yield tick,bytes(palette),bytes(pixels)
results=[]
lines=json.loads((O/'budget.json').read_text())['display_lines']
for match in range(14):
 original=(R/f'default/playable/SC{68+match}.DAT').read_bytes();compact=(O/f'SC{68+match}.DAT').read_bytes()
 assert compact[280:284]==(b'HUD3' if lines==192 else b'HUD2')
 command=struct.unpack_from('<H',original,256)[0]
 assert compact[19840:command]==original[19840:command],('audio',match)
 count=0
 for old,new in zip_longest(frames(original),frames(compact)):
  assert old is not None and new is not None,('frame count',match)
  t,pal,pix=old;nt,npal,npix=new
  assert t==nt,(match,t,'timing')
  if pix is not None:
   if lines==192:
    from compact_hud import crop_rgb
    rgb=bytes(pal[c*256+v] for v in pix for c in range(3))
    actual=bytes(npal[c*256+v] for v in npix[:192*80] for c in range(3))
    assert actual==crop_rgb(rgb),(match,t,'RGB pixels')
   else:assert pal==npal and npix[:200*80]==pix[20*80:44*80]+pix[48*80:224*80],(match,t,'palette/pixels')
   count+=1
 results.append(dict(match=match,frames=count,pixels=count*lines*240))
report=dict(passed=True,scenes=results,display_lines=lines,all_audio_preserved=True,all_timestamps_preserved=True,elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'compact-intro-assets-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
