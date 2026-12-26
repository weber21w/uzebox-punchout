/* v143: overlap mask preparation with SPI command transfer latency. */
#include <avr/io.h>
.section .text.PO_NativeMaskStreamFused_Rows,"ax",@progbits
.global PO_NativeMaskStreamFused_Rows
.type PO_NativeMaskStreamFused_Rows,@function
.macro fused_mask_gap
 .rept 3
 ld r17,-Z
 push r17
 .endr
 nop
 nop
 nop
.endm
PO_NativeMaskStreamFused_Rows:
 tst r19
 breq .Lfused_empty
.Lfused_loop:
 rcall .Lfused_render
 sbi _SFR_IO_ADDR(PORTA),4
 movw r30,r14
 ld r20,Z+
 movw r14,r30
 sub r24,r10
 cp r24,r20
 brlo .Lfused_underflow
 movw r20,r8
 movw r8,r10
 movw r10,r20
 add r12,r4
 adc r13,r1
 adc r18,r1
 andi r18,1
 dec r19
 brne .Lfused_loop
.Lfused_empty:
 ldi r24,1
 ret
.Lfused_underflow:
 clr r24
 ret
.Lfused_render:
 movw r26,r8
 adiw r26,15
 movw r30,r26
 movw r24,r10
 ldi r16,15
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 fused_mask_gap
 out _SFR_IO_ADDR(SPDR),r18
 fused_mask_gap
 out _SFR_IO_ADDR(SPDR),r13
 fused_mask_gap
 out _SFR_IO_ADDR(SPDR),r12
 fused_mask_gap
 out _SFR_IO_ADDR(SPDR),r4
 .rept 3
 ld r17,-Z
 push r17
 .endr
 /* Forty-eight clocks recovered from serial preparation. This balanced
  * placeholder is not a packet producer. A future bounded ASM CPU/SRAM job
  * must preserve owned stream state, palette, X and mask-stack contents;
  * it cannot use SPI while this selected read owns the bus. */
.global PO_NativeMaskStreamFused_WorkBegin
PO_NativeMaskStreamFused_WorkBegin:
 ldi r23,16
1:
 dec r23
 brne 1b
.global PO_NativeMaskStreamFused_WorkEnd
PO_NativeMaskStreamFused_WorkEnd:
 rcall hsync_pulse
 nop
 nop
 nop
 rjmp PO_NativeMaskRaster_Active
.size PO_NativeMaskStreamFused_Rows,.-PO_NativeMaskStreamFused_Rows
