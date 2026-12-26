"""Execute original Mac fall streams with controlled retreat-completion signals.

This is a script unit test, not a full fight replay. It verifies the earliest
$BB poll and the first referee count for both fall directions at boundary ages.
"""
import hashlib,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'tools'))
from mini6502 import CPU
rom=(R/'assets/punchout.nes').read_bytes();prg=rom[16:131088];base=bytearray(65536)
base[0x8000:0xa000]=prg[11*8192:12*8192];base[0xa000:]=prg[13*8192:]
def call(m):
 c=CPU(m);c.pc=0x8319;c.depth=1;c.push(0x6f);c.push(0xff)
 for _ in range(20000):
  if c.pc==0x7000:return
  c.step()
 raise AssertionError(hex(c.pc))
results=[]
for match,fatal in ((1,95),(3,566)):
 native=(R/f'build/mac-mash/native/m{match:02}.ram').read_bytes();entry=native[(fatal-1)*2048:fatal*2048]
 for retreat in (1,30,73,77,78,79,100,150,250):
  m=bytearray(base);m[:2048]=entry;first_poll=None;first_count=None
  for age in range(1,retreat+240):
   m[0xbb]=128 if age<retreat else 0;call(m)
   if m[0x54:0x56]==bytes((0x4c,0x9e)) and m[0x53]==0x16 and first_poll is None:first_poll=age
   if m[0xc1]==154:first_count=age;break
  expected=max(78,retreat)
  result=dict(script=entry[0x50],retreat_age=retreat,poll_age=first_poll,count_age=first_count,passed=first_poll==expected and first_count==expected+116)
  results.append(result);print(result,flush=True)
report=dict(passed=all(r['passed'] for r in results),cases=results,rom_sha256=hashlib.sha256(rom).hexdigest(),scope=__doc__.strip())
(R/'build/mac-poll/script-validation.json').write_text(json.dumps(report,indent=2)+'\n')
assert report['passed']
