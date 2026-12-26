"""Execute the SPI HUD loop, including AVR zero-flag behavior and pixel cycles."""
from pathlib import Path
import json,random,sys
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
crowd='--crowd' in sys.argv
s=(R/'src'/('crowd_ring_video.inc' if crowd else 'spi_ring_video.inc')).read_text();s=s[s.index('.Lring_spi_third:'):s.index('.global po_top_pixels_done')]
ops=[];labels={}
for line in s.splitlines():
 line=line.strip()
 if line.endswith(':'):labels[line[:-1]]=len(ops)
 elif line:ops.append(line)
lookup=json.loads((O/'ring-spi-report.json').read_text())['lookup'];rng=random.Random(2040)
if crowd:lookup+= [[rng.randrange(256) for _ in range(3)] for _ in range(192-len(lookup))]
for trial in range(20):
 ids=[rng.randrange(len(lookup)) for _ in range(80)];ram=bytearray(65536)
 shift=64 if crowd else 0
 for i,t in enumerate(lookup):
  if crowd:ram[0x700+shift+i],ram[0x600+shift+i],ram[0x100+shift+i]=t
  else:ram[0x700+i],ram[0x800+i],ram[0x790+i]=t
 reg=[0]*32;reg[2]=7;reg[17]=80;reg[18]=255;zero=False;pc=labels['.Lring_spi_first'];at=0;clock=0;pixels=[];times=[]
 reg[9]=shift
 def r(n):return 30 if n=='ZL' else 31 if n=='ZH' else int(n[1:])
 for _ in range(2000):
  if pc==len(ops):break
  op,*args=ops[pc].replace(',',' ').split();pc+=1
  if op=='mov':reg[r(args[0])]=reg[r(args[1])];clock+=1
  elif op=='ldi':reg[r(args[0])]=int(args[1]);clock+=1
  elif op=='add':
   i=r(args[0]);reg[i]=(reg[i]+reg[r(args[1])])&255;zero=reg[i]==0;clock+=1
  elif op=='in':reg[r(args[0])]=ids[at]+shift;at+=1;clock+=1
  elif op=='out':
   if args[0]=='VIDEO_PORT':pixels.append(reg[r(args[1])]);times.append(clock)
   clock+=1
  elif op=='ld':reg[r(args[0])]=ram[reg[30]+256*reg[31]];clock+=2
  elif op in ('inc','dec','subi','clr'):
   i=r(args[0]);reg[i]=(reg[i]+(1 if op=='inc' else -1 if op=='dec' else -int(args[1]) if op=='subi' else -reg[i]))&255
   zero=reg[i]==0;clock+=1
  elif op=='brne':
   clock+=1
   if not zero:pc=labels[args[0]];clock+=1
  elif op=='nop':clock+=1
  else:raise AssertionError(ops[pc-1])
 else:raise AssertionError('HUD loop did not terminate')
 assert at==80 and pixels==[c for i in ids for c in lookup[i]]+[0]
 assert all(b-a==6 for a,b in zip(times[:239],times[1:240])),times
print('PASS: 20 SPI HUD rows, 240 exact pixels, six-clock cadence and branch flags')
