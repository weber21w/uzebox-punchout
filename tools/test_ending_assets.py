"""Replay the shipped ending stream against original-ROM NMI captures."""
from pathlib import Path
import os,hashlib,json,struct
from capture_ending import capture
R=Path(__file__).resolve().parents[1]
O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/training-runtime'))
native=capture();checks=[]
for i,card in enumerate(native['cards']):
 resource=27+i;raw=(O/f'SC{resource-14}.DAT').read_bytes()
 with (O/'PUNCHOUT.UZE').open('rb') as cartridge:
  cartridge.seek(61952+8+resource*4);sector,count=struct.unpack('<HH',cartridge.read(4))
  cartridge.seek(sector*512);assert cartridge.read(count*512)==raw,'Stale cartridge ending payload'
 assert raw[260:264]==b'END2' and raw[12]==0
 palette=bytearray(raw[512:1280]);pixels=bytearray(raw[1280:19840]);at=struct.unpack_from('<H',raw,256)[0]
 ignored={y*240+x for y in range(160,168) for a in (75,84,102,111,129,138) for x in range(a,a+9)} if i==11 else set()
 def check(tick):
  matches=[f for f in card['frames'] if f[0]-card['start']==tick];assert len(matches)==1
  actual=bytes(palette[c*256+v] for v in pixels for c in range(3));expected=matches[0][2]
  assert all(a==b for n,(a,b) in enumerate(zip(actual,expected)) if n not in ignored),(resource,tick)
 check(0);count=1
 while True:
  due=struct.unpack_from('<H',raw,at)[0];at+=2
  while True:
   dst=struct.unpack_from('<H',raw,at)[0];at+=2
   if dst in (65532,65534,65535):break
   n,src=struct.unpack_from('<BH',raw,at);at+=3
   assert src+n<=len(raw)
   if dst&32768:
    dst&=32767;assert dst+n<=768;palette[dst:dst+n]=raw[src:src+n]
   else:
    assert 1280<=dst and dst+n<=19840;pixels[dst-1280:dst-1280+n]=raw[src:src+n]
  if dst==65535:check(due);count+=1;continue
  assert due==card['end']-card['start'] and dst==(65532 if i==11 else 65534)
  assert count==len(card['frames']);break
 checks.append(dict(resource=resource,states=count,fields=due,live_record=i==11))
# Every control-return resource must carry the native clock contract used by AVR.
entries=0
for n in range(14):
 raw=(O/f'SC{68+n}.DAT').read_bytes();assert raw[10]==0 and raw[276]==2;entries+=1
 for rn in (2,3):
  raw=(R/f'build/complete-round-returns/m{n:02}-r{rn}.DAT').read_bytes()
  assert raw[10]==1 and raw[276]==2;entries+=1
report=dict(passed=True,pages=checks,native_clock_entry_resources=entries,
 elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
 cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'ending-assets-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
