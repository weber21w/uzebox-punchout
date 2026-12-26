"""Generate cycle-balanced SPI receive/clear slots: 64 bytes per 192 pixels."""
from pathlib import Path
ops=[];cleared=89;received=0
for p in range(192):
 ops+=[' ld r20,Y+'];phase=p%3
 if phase==0:
  received+=1;ops+=[' in r19,_SFR_IO_ADDR(SPDR)',(' out _SFR_IO_ADDR(SPDR),r18' if received<64 else ' nop'),' nop']
 elif phase==1:ops+=[' st X+,r19',' nop']
 elif p==167:
  # Both CPSE paths cost two cycles. Short rows redirect the final eight stores.
  ops+=[' cpse r2,r3',' movw XL,r16',' nop']
 else:ops+=[' st Z+,r11',' nop'];cleared+=1
 ops+=[' out VIDEO_PORT,r20']
assert cleared==152 and received==64
(Path(__file__).resolve().parents[1]/'src/RealtimeMode/pixels.inc').write_text('/* Generated six-clock pixels; mutable columns 32..183 only. */\n'+'\n'.join(ops)+'\n')
