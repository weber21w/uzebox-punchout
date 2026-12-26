/* Custom owned-register row streamer; see NativeMaskStream.h. */
#include <avr/io.h>
.section .text.PO_NativeMaskStream_Rows,"ax",@progbits
.global PO_NativeMaskStream_Rows
.type PO_NativeMaskStream_Rows,@function
.macro stream_wait15
 ldi r23,5
1:
 dec r23
 brne 1b
.endm
PO_NativeMaskStream_Rows:
 tst r19
 breq .Lstream_empty
.Lstream_loop:
 rcall .Lstream_render
 sbi _SFR_IO_ADDR(PORTA),4
 /* A received row is published only after the producer's complete packet
  * length is available. Length metadata itself is trusted and immutable. */
 movw r30,r14
 ld r20,Z+
 movw r14,r30
 sub r24,r10
 cp r24,r20
 brlo .Lstream_underflow
 movw r20,r8
 movw r8,r10
 movw r10,r20
 add r12,r4
 adc r13,r1
 adc r18,r1
 andi r18,1
 dec r19
 brne .Lstream_loop
.Lstream_empty:
 ldi r24,1
 ret
.Lstream_underflow:
 clr r24
 ret
.Lstream_render:
 movw r26,r8
 adiw r26,15
 movw r30,r26
 movw r24,r10
 ldi r16,15
 .rept 15
 ld r17,-Z
 push r17
 .endr
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 stream_wait15
 out _SFR_IO_ADDR(SPDR),r18
 stream_wait15
 out _SFR_IO_ADDR(SPDR),r13
 stream_wait15
 out _SFR_IO_ADDR(SPDR),r12
 stream_wait15
 out _SFR_IO_ADDR(SPDR),r4
 rcall hsync_pulse
 nop
 nop
 nop
 rjmp PO_NativeMaskRaster_Active
.size PO_NativeMaskStream_Rows,.-PO_NativeMaskStream_Rows
