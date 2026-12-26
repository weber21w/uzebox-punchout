/* Private C ABI: row25:24, records23:22, count20, palette19:18 -> bool24.
 * No globals or SPI access. r1 remains zero; only Y needs saving.
 * Each pixel path has exactly nine clocks after its packed byte is acquired.
 * ANDI's Z flag survives LD/CPSE/ST, balancing transparent pointer advancement
 * against opaque ST X+. SWAP adds one clock before each second nibble.
 */
#include "NativePackedSpriteRows.h"
.section .text.PO_NativePackedSpriteRows_Draw,"ax",@progbits
.global PO_NativePackedSpriteRows_Draw
.type PO_NativePackedSpriteRows_Draw,@function
PO_NativePackedSpriteRows_Draw:
 cpi r20,PO_PACKED_SPRITE_MAX_RECORDS+1
 brsh .Lpacked_bad
 tst r18
 brne .Lpacked_bad
 tst r19
 breq .Lpacked_bad
 mov r0,r24
 or r0,r25
 breq .Lpacked_bad
 tst r20
 breq .Lpacked_good
 mov r0,r22
 or r0,r23
 breq .Lpacked_bad
 rjmp .Lpacked_begin
.Lpacked_bad:
 clr r24
 ret
.Lpacked_good:
 ldi r24,1
 ret
.Lpacked_begin:
 push r28
 push r29
 movw r28,r22
 mov r31,r19
.Lpacked_record:
 movw r26,r24
 ld r21,Y+
 add r26,r21
 adc r27,r1
.macro packed_pixel
 mov r30,r21
 andi r30,15
 ld r0,Z
 cpse r30,r1
 st X+,r0
 brne .Lpacked_advance_\@
 adiw r26,1
.Lpacked_advance_\@:
.endm
 .rept 4
 ld r21,Y+
 packed_pixel
 swap r21
 packed_pixel
 .endr
 dec r20
 breq .Lpacked_done
 rjmp .Lpacked_record
.Lpacked_done:
 pop r29
 pop r28
 ldi r24,1
 ret
.size PO_NativePackedSpriteRows_Draw,.-PO_NativePackedSpriteRows_Draw
