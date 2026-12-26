/* IR54 ID -> exact22-byte immutable source, no SPI and no private frame.
 * state=r25:r24, id=r23:r20, output=r19:r18. Only caller-saved registers
 * and r1 are used; r1 is restored after the 16x8 multiply. */
.macro ir_need condition,target
 \condition .Lir_ok_\@
 rjmp \target
.Lir_ok_\@:
.endm
.section .text.PO_NativeImmutableSources_Address,"ax",@progbits
.global PO_NativeImmutableSources_Address
.type PO_NativeImmutableSources_Address,@function
PO_NativeImmutableSources_Address:
 mov r0,r24
 or r0,r25
 ir_need brne,.Lir_zero
 mov r0,r18
 or r0,r19
 ir_need brne,.Lir_zero
 mov r0,r22
 or r0,r23
 ir_need breq,.Lir_zero
 movw r30,r24
 ldd r24,Z+25
 cpi r24,1
 ir_need breq,.Lir_zero
 ldd r25,Z+23
 tst r25
 ir_need brne,.Lir_zero
 cpi r25,4
 ir_need brlo,.Lir_zero
 ld r22,Z
 ldd r23,Z+1
 cp r20,r22
 cpc r21,r23
 ir_need brlo,.Lir_zero
 adiw r30,26
.Lir_segment:
 ld r22,Z
 ldd r23,Z+1
 cp r20,r22
 cpc r21,r23
 brlo .Lir_next
 movw r26,r20
 sub r26,r22
 sbc r27,r23
 ldd r22,Z+2
 ldd r23,Z+3
 cp r26,r22
 cpc r27,r23
 brlo .Lir_found
.Lir_next:
 adiw r30,8
 dec r25
 brne .Lir_segment
 rjmp .Lir_zero
.Lir_found:
 ldd r24,Z+7
 tst r24
 ir_need breq,.Lir_zero
 ldd r24,Z+6
 cpi r24,2
 ir_need brlo,.Lir_zero
 /* product r22:r21:r20 = relative ID *22, up to20 significant bits. */
 ldi r23,22
 mul r26,r23
 movw r20,r0
 mul r27,r23
 clr r22
 add r21,r0
 adc r22,r1
 clr r1
 ldd r26,Z+4
 ldd r27,Z+5
 add r20,r26
 adc r21,r27
 adc r22,r24
 cpi r22,2
 ir_need brlo,.Lir_zero
 /* A complete22-byte row must fit the same64KiB bank. */
 cpi r21,255
 brne .Lir_publish
 cpi r20,235
 ir_need brlo,.Lir_zero
.Lir_publish:
 movw r26,r18
 st X+,r20
 st X+,r21
 st X+,r22
 st X,r1
 ldi r24,1
 ret
.Lir_zero:
 ldi r24,0
 ret
.size PO_NativeImmutableSources_Address,.-PO_NativeImmutableSources_Address
