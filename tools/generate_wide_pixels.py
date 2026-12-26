"""240 alternating 5/6-clock pixels; SPI writes never overtake clearing.

89 pixels are cleared before scanout. Finish the remaining 63 while receiving
SPI bytes. Even the rightmost possible sprite starts behind the clear cursor.
"""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
ops=[];clock=0;received=stored=cleared=0;ready=0;pending=False;send_pending=False;redirected=False
receives=[]
for x in range(240):
 flash=x<8 or x>=232;duration=5+(x&1);load=3 if flash else 2
 ops.append(' lpm r20,Z+' if flash else ' ld r20,Y+');clock+=load
 spare=duration-load-1
 if x==8:
  ops+=[' movw r22,ZL',' movw ZL,r24'];spare-=2;clock+=2
 reserved=2 if x==231 else 0
 while spare>reserved:
  available=spare-reserved;code=None;cost=0;kind=None
  if send_pending:code=['out _SFR_IO_ADDR(SPDR),r18' if received<64 else 'nop'];cost=1;kind='send'
  elif pending and available>=2 and cleared>=stored:code=['st X+,r19'];cost=2;kind='store'
  elif stored==56 and not redirected and available>=2:code=['cpse r2,r3','movw XL,r16'];cost=2;kind='redirect'
  elif not pending and received<64 and clock>=ready:code=['in r19,_SFR_IO_ADDR(SPDR)'];cost=1;kind='receive'
  elif not pending and received<64 and available>=2 and clock+2>=ready:code=['nop'];cost=1
  elif 8<=x<231 and available>=2 and cleared<63:
   code=['st Z+,r11'];cost=2;kind='clear'
  if code is None:code=['nop'];cost=1
  ops.extend(' '+line for line in code);clock+=cost;spare-=cost
  if kind=='store':stored+=1;pending=False
  elif kind=='receive':received+=1;pending=True;send_pending=True;receives.append(clock)
  elif kind=='send':send_pending=False;ready=clock+16
  elif kind=='redirect':redirected=True
  elif kind=='clear':cleared+=1
 if x==231:
  assert cleared==63,(stored,cleared)
  ops+=[' movw r24,ZL',' movw ZL,r22'];clock+=2
 ops.append(' out VIDEO_PORT,r20');clock+=1
assert clock==1320 and stored==64 and received==64 and cleared==63
(root/'src/RealtimeMode/wide_pixels.inc').write_text('/* Generated: 240 pixels, 1320 clocks. */\n'+'\n'.join(ops)+'\n')
print('240-pixel schedule:',clock,'clocks;',cleared,'pixels cleared in line; SPI read intervals',min(b-a for a,b in zip(receives,receives[1:])),max(b-a for a,b in zip(receives,receives[1:])))



