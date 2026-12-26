from pathlib import Path
import sys,random
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'tools'))
from generate_packed_pixels import generate
ops,report=generate(75)
assert report['complete'] and report['total_cycles']==1519
assert len(report['video_output_cycles'])==240
assert set(b-a for a,b in zip(report['video_output_cycles'],report['video_output_cycles'][1:]))=={6}
for seed in range(100):
 rng=random.Random(seed);mem=bytearray(4096);floor=40
 old=bytes(rng.randrange(256) for _ in range(224));mem[512:736]=old
 palette=bytes((v>>4)*13 for v in range(256));mem[256:512]=palette
 source=bytes(rng.randrange(256) for _ in range(32));incoming=iter(source)
 regs={f'r{i}':0 for i in range(32)};regs.update(r11=floor,r18=255,r30=52,r31=3)
 xp=768+80;yp=512;outputs=[];last_spi=None
 mem[768+48:768+52]=bytes([floor])*4 # four clears in the mixer wait
 for clock,op,cost in ops:
  ins,*tail=op.split(None,1);args=tail[0].split(',') if tail else []
  if ins=='nop':continue
  if ins=='ldi':regs[args[0]]=int(args[1])
  elif ins=='mov':regs[args[0]]=regs[args[1]]
  elif ins=='swap':v=regs[args[0]];regs[args[0]]=((v<<4)|(v>>4))&255
  elif ins=='in':
   assert last_spi is not None and clock-last_spi>=17
   regs[args[0]]=next(incoming)
  elif ins=='out':
   if args[0]=='0x2e':last_spi=clock
   else:outputs.append(regs[args[1]])
  elif ins=='ld':
   if args[1]=='Z':a=regs['r30']+256*regs['r31']
   else:a=yp;yp+=args[1].endswith('+')
   regs[args[0]]=mem[a]
  elif ins=='st':
   if args[0]=='Z+':
    a=regs['r30']+256*regs['r31'];regs['r30']=(a+1)&255;regs['r31']=(a+1)>>8
   elif args[0]=='Y+':a=yp;yp+=1
   else:a=xp;xp+=1
   mem[a]=regs[args[1]]
  else:raise AssertionError(op)
 assert outputs==[floor]*8+list(old)+[floor]*8
 assert mem[848:912]==bytes(c for b in source for c in (palette[b],palette[((b<<4)|(b>>4))&255]))
 assert mem[816:848]==bytes([floor])*32
 assert mem[608:720]==bytes([floor])*112
print('PASS: 100 randomized rows; exact pixels, clearing, six-clock cadence and SPI deadlines')
