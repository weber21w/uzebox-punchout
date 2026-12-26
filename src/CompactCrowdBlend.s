/* Indexed4 blending for the compact crowd compositor.
 * dst=r25:r24, src=r23:r22, bytes=r20, odd nibble=r18.
 * Skip completely transparent bytes. At even alignment, copy completely
 * opaque bytes without reading the background; mask only partial bytes.
 * Odd alignment preserves both boundary nibbles. No IRQ masking or SPI.
 * Y and all AVR callee-saved registers survive; r1 remains zero. */
.section .text.CompactCrowdBlend,"ax",@progbits
.global CompactCrowdBlend
.type CompactCrowdBlend,@function
CompactCrowdBlend:
 tst r20
 brne .Lcompact_blend_start
 ret
.Lcompact_blend_start:
 push r28
 push r29
 movw r28,r24
 movw r26,r22
 tst r18
 brne .Lcompact_blend_odd
.Lcompact_blend_even:
 ld r18,X+
 tst r18
 breq .Lcompact_even_zero
 cpi r18,16
 brlo .Lcompact_even_low
 mov r21,r18
 andi r21,15
 breq .Lcompact_even_high
 st Y+,r18
 dec r20
 brne .Lcompact_blend_even
 rjmp .Lcompact_blend_done
.Lcompact_even_low:
 ld r19,Y
 andi r19,0xf0
 or r19,r18
 st Y+,r19
 dec r20
 brne .Lcompact_blend_even
 rjmp .Lcompact_blend_done
.Lcompact_even_high:
 ld r19,Y
 andi r19,0x0f
 or r19,r18
 st Y+,r19
 dec r20
 brne .Lcompact_blend_even
 rjmp .Lcompact_blend_done
.Lcompact_even_zero:
 adiw r28,1
 dec r20
 brne .Lcompact_blend_even
 rjmp .Lcompact_blend_done
.Lcompact_blend_odd:
 ld r18,X+
 tst r18
 breq .Lcompact_odd_zero
 mov r21,r18
 swap r21
 andi r21,0x0f
 ld r19,Y
 tst r21
 breq 1f
 andi r19,0xf0
 or r19,r21
1:
 st Y+,r19
 andi r18,0x0f
 swap r18
 ld r19,Y
 tst r18
 breq 2f
 andi r19,0x0f
 or r19,r18
2:
 st Y,r19
 dec r20
 brne .Lcompact_blend_odd
 rjmp .Lcompact_blend_done
.Lcompact_odd_zero:
 adiw r28,1
 dec r20
 brne .Lcompact_blend_odd
.Lcompact_blend_done:
 pop r29
 pop r28
 ret
.size CompactCrowdBlend,.-CompactCrowdBlend
