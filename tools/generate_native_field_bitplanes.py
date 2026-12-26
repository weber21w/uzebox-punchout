#!/usr/bin/env python3
"""Derive the original mapper with eight-lane saturated sprite evaluation."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

SPRITES=r'''
 /* Four30-byte bitplanes encode counts0..8. The fourth plane saturates.
  * For a sprite at Y, process [Y,Y+15] as at most three byte masks. */
 movw r10,r4
 ldi r18,64
 mov r12,r18
.Lbits_sprite:
 movw r30,r10
 ld r18,Z+
 ld r19,Z+
 ld r20,Z+
 adiw r30,1
 movw r10,r30
 cpi r18,240
 brlo 1f
 rjmp .Lbits_next_sprite
1:
 mov r14,r18
 lsr r14
 lsr r14
 lsr r14
 andi r18,7
 ldi r30,lo8(po_native_field_batch_bits)
 ldi r31,hi8(po_native_field_batch_bits)
 add r30,r18
 adc r31,r1
 lpm r21,Z
 dec r21
 mov r16,r21
 com r21
 mov r15,r21
 ldi r18,4
 cpi r19,253
 brne 1f
 ldi r18,2
 rjmp 2f
1:
 cpi r19,255
 brne 3f
 ldi r18,1
2:
 sbrs r20,7
 rjmp 3f
 ldi r19,2
 eor r18,r19
3:
 mov r13,r18
 clr r17
.Lbits_span:
 mov r18,r14
 cpi r18,30
 brlo 1f
 rjmp .Lbits_next_sprite
1:
 mov r18,r15
 tst r17
 breq 2f
 ldi r18,255
 cpi r17,1
 breq 2f
 mov r18,r16
2:
 tst r18
 brne 1f
 rjmp .Lbits_next_sprite
1:
 movw r30,r2
 subi r30,lo8(-90)
 sbci r31,hi8(-90)
 add r30,r14
 adc r31,r1
 ld r19,Z
 mov r23,r19
 com r23
 and r23,r18
 brne 1f
 rjmp .Lbits_next_span
1:
 movw r28,r2
 add r28,r14
 adc r29,r1
 ld r20,Y
 mov r21,r20
 and r21,r23
 eor r20,r23
 st Y,r20
 ldd r20,Y+30
 mov r22,r20
 and r22,r21
 eor r20,r21
 std Y+30,r20
 ldd r20,Y+60
 mov r24,r20
 and r24,r22
 eor r20,r22
 std Y+60,r20
 or r19,r24
 st Z,r19
 /* Triggers are applied only to lanes eligible BEFORE the increment. */
 mov r18,r13
 cpi r18,4
 breq .Lbits_next_span
 sbrc r13,1
 rjmp .Lbits_second_half
 tst r17
 breq .Lbits_first_mask
 cpi r17,1
 brne .Lbits_next_span
 mov r18,r16
 rjmp .Lbits_trigger
.Lbits_second_half:
 tst r17
 breq .Lbits_next_span
 cpi r17,1
 breq .Lbits_first_mask
 mov r18,r16
 rjmp .Lbits_trigger
.Lbits_first_mask:
 mov r18,r15
.Lbits_trigger:
 and r18,r23
 breq .Lbits_next_span
 movw r30,r2
 subi r30,lo8(-368)
 sbci r31,hi8(-368)
 add r30,r14
 adc r31,r1
 ld r19,Z
 or r19,r18
 st Z,r19
 adiw r30,30
 ld r19,Z
 sbrs r13,0
 rjmp .Lbits_clear
 or r19,r18
 rjmp .Lbits_store
.Lbits_clear:
 com r18
 and r19,r18
.Lbits_store:
 st Z,r19
.Lbits_next_span:
 inc r14
 inc r17
 cpi r17,3
 breq .Lbits_next_sprite
 rjmp .Lbits_span
.Lbits_next_sprite:
 dec r12
 breq 1f
 rjmp .Lbits_sprite
1:
 /* An unfilled evaluation slot fetches FE, overriding every earlier FD. */
 movw r26,r2
 subi r26,lo8(-90)
 sbci r27,hi8(-90)
 movw r30,r2
 subi r30,lo8(-368)
 sbci r31,hi8(-368)
 movw r28,r2
 subi r28,lo8(-398)
 sbci r29,hi8(-398)
 ldi r19,30
.Lbits_dummy:
 ld r21,X+
 com r21
 ld r18,Z
 or r18,r21
 st Z+,r18
 ld r18,Y
 or r18,r21
 st Y+,r18
 dec r19
 brne .Lbits_dummy
'''

def generate():
    text=(ROOT/'src/NativeFieldBandBase.inc').read_text()
    old=' movw r30,r2\n ldi r18,240\n1:\n st Z+,r1'
    assert text.count(old)==1
    text=text.replace(old,old.replace('240','120'))
    start=text.index(' movw r12,r4\n');end=text.index('.Lbatch_background:\n',start)
    text=text[:start]+SPRITES+text[end:]
    text='/* Derived by tools/generate_native_field_bitplanes.py. */\n'+text
    (ROOT/'src/NativeFieldBitplanes.inc').write_text(text)
    (ROOT/'src/NativeFieldBitplanes.s').write_text('#include "NativeFieldBitplanes.inc"\n')

if __name__=='__main__':generate()
