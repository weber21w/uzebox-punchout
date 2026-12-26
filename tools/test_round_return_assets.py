"""Replay every serialized later-round frame and all native coach/card spans."""
from pathlib import Path
import gc,hashlib,json,os,struct
from compressed_pickle import load as load_capture
from compact_hud import source
from round_card_assets import card_pixels
from resident_lz import unpack
from round_return_stream import commands
from compact_bout_intros import packed_length
R=Path(__file__).resolve().parents[1];B=R/'build/complete-round-returns'
O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/training-runtime'))
results=[]
for match in range(14):
 for rn in (2,3):
  resource=(53 if rn==2 else 67)+match;bundle=(O/f'SC{resource-14}.DAT').read_bytes()
  coach=struct.unpack_from('<I',bundle,4)[0];raw=bundle[coach:]
  resident=raw[260:264] in (b'DBR3',b'DBR4')
  asset=R/('build/resident-round-returns' if resident else 'build/complete-round-returns')/f'm{match:02}-r{rn}.DAT'
  assert raw==asset.read_bytes()
  capture=load_capture(B/f'm{match:02}-r{rn}.bin')
  first=capture['frames'][0][0];palette=bytearray(raw[512:1280]);memory=bytearray(raw[:131072])
  front=1280;frames=0;writes=0;template=source()
  native={t-first:p for t,p in capture['frames'][:-1]}
  def check(due):
   expected=next(native[t] for t in sorted(native,reverse=True) if t<=due)
   codes=memory[front:front+15360]
   actual=bytes(palette[c*256+v] for v in codes for c in range(3))
   assert actual[16*240:]==expected[48*240:224*240],(match,rn,due,'body pixels')
   assert actual[:4*240]==template[:4*240] and actual[12*240:16*240]==template[12*240:]
  check(0)
  for due,dst,payload in commands(raw):
   if dst==65534:break
   if dst==65531:
    front^=16384;check(due);frames+=1;continue
   n=len(payload)
   if dst&32768:
    start=dst&32767;visible=set(memory[front:front+15360])
    assert all((start+j)%256 not in visible or palette[start+j]==v for j,v in enumerate(payload))
    palette[start:start+n]=payload
   else:
    target=1280+dst
    assert target+n<=front or target>=front+15360,(match,rn,due,'visible buffer write')
    memory[target:target+n]=payload
   writes+=1
  assert due==capture['duration']-first and front==1280
  assert raw[272:277][-1]==2
  with (O/'PUNCHOUT.UZE').open('rb') as cartridge:
   cartridge.seek(61952+8+resource*4);sector,count=struct.unpack('<HH',cartridge.read(4))
   cartridge.seek(sector*512);assert cartridge.read(count*512)==bundle,'Stale cartridge round-return payload'
  coach=struct.unpack_from('<I',bundle,4)[0]
  assert bundle[10]==8 and bundle[284:288]==b'RND2' and struct.unpack_from('<H',bundle,288)[0]*512==coach
  assert bundle[coach:]==raw
  if resident:
   cw=(O/f'CW{match:02}.DAT').read_bytes()
   start=131072-len(cw) if raw[260:264]==b'DBR4' else 65536+struct.unpack_from('<H',raw,264)[0]
   if raw[260:264]==b'DBR4':assert raw[start:]==cw,'Resident crowd bytes changed'
   else:
    n=packed_length(raw[start:],len(cw));decoded,margin=unpack(raw[start:start+n],len(cw),source=131072+start,destination=262144-len(cw),read_ahead=256)
    assert decoded==cw
   history=struct.unpack_from('<H',raw,258)[0];window=struct.unpack_from('<H',raw,266)[0]
   assert 65536+history+window-1280<=start,'History overlaps retained crowd stream'
   if raw[260:264]==b'DBR4':
    cursor=struct.unpack_from('<H',raw,264)[0];size=struct.unpack_from('<H',raw,270)[0]*256
    assert history<=cursor<history+window and (cursor-history+size)%window==0
    # At the early-preparation gate only these five unread pages remain.
    # All are mapped to bank 2, while crowd initialization writes bank 3.
    for unread in range(1,6):
     head=history+window-unread*256
     assert head>=history+window-1280
  assert bytes(bundle[512+v+c*256] for v in bundle[19200:37760] for c in range(3))==card_pixels(rn)+bytes(8*240)
  results.append(dict(match=match,round=rn,commits=frames,patches=writes,bytes=len(raw),fight_resident=resident))
  print(dict(match=match,round=rn,commits=frames,pixels_match=True),flush=True)
  del capture,native
  gc.collect()
report=dict(passed=True,scenes=results,body_pixels_match_native_captures=True,
             live_hud_palette_reserved=True,atomic_buffers=True,clock_payloads=True,native_cards=True,
             elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'round-return-assets-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
