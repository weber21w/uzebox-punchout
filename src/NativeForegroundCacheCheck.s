/* Exact FC67 snapshot comparison. AVR ABI: source24,offset22,bytes20,n18.
 * Check OAM12..255 followed by the five height/bank/match/scroll bytes.
 * No static state, saved registers, hash collision, or input mutation.
 */
.section .text.PO_NativeForegroundCache_Check,"ax",@progbits
.global PO_NativeForegroundCache_Check
.type PO_NativeForegroundCache_Check,@function
PO_NativeForegroundCache_Check:
 mov r0,r24
 or r0,r25
 breq .Lcache_bad
 mov r0,r20
 or r0,r21
 breq .Lcache_bad
 tst r18
 breq .Lcache_bad
 tst r23
 brne .Lcache_bad
 cpi r22,249
 brsh .Lcache_bad
 ldi r19,249
 sub r19,r22
 cp r19,r18
 brlo .Lcache_bad
 movw r30,r24
 ld r26,Z
 ldd r27,Z+1
 mov r0,r26
 or r0,r27
 breq .Lcache_bad
 cpi r22,244
 brlo .Lcache_oam
 movw r26,r24
 add r26,r22
 adc r27,r1
 subi r26,lo8(241)
 sbci r27,hi8(241)
 rjmp .Lcache_data
.Lcache_oam:
 adiw r26,12
 add r26,r22
 adc r27,r1
.Lcache_data:
 movw r30,r20
.Lcache_loop:
 cpi r22,244
 brne 1f
 movw r26,r24
 adiw r26,3
1:
 ld r19,X+
 ld r0,Z+
 cp r19,r0
 brne .Lcache_bad
 inc r22
 dec r18
 brne .Lcache_loop
 ldi r24,1
 ret
.Lcache_bad:
 clr r24
 ret
.size PO_NativeForegroundCache_Check,.-PO_NativeForegroundCache_Check
