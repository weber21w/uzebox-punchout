/* Exact ordered five-byte sprite-row keys. With the full307-byte buffer,
 * all61 sprites fit and one OAM pass suffices. Smaller buffers retain the
 * original bounded C path, including atomic destination failure. No SPI or
 * static SRAM. C ABI source24/to22/capacity20 -> length24 (FFFF on invalid).
 */
.section .text.PO_NativeRow_Foreground,"ax",@progbits
.global PO_NativeRow_Foreground
.type PO_NativeRow_Foreground,@function
PO_NativeRow_Foreground:
 cpi r21,1
 brlo .Lrow_bounded
 brne .Lrow_fast
 cpi r20,51
 brsh .Lrow_fast
.Lrow_bounded:
 jmp PO_NativeRow_ForegroundBounded
.Lrow_fast:
 push r16
 push r17
 push r28
 push r29
 mov r0,r24
 or r0,r25
 brne 1f
 rjmp .Lrow_bad
1:
 mov r0,r22
 or r0,r23
 brne 1f
 rjmp .Lrow_bad
1:
 movw r30,r24
 movw r28,r22
 ld r26,Z+
 ld r27,Z+
 mov r0,r26
 or r0,r27
 brne 1f
 rjmp .Lrow_bad
1:
 ld r18,Z+
 cpi r18,80
 brsh 1f
 rjmp .Lrow_bad
1:
 cpi r18,224
 brlo 1f
 rjmp .Lrow_bad
1:
 ld r19,Z+
 cpi r19,8
 breq 1f
 cpi r19,16
 breq 1f
 rjmp .Lrow_bad
1:
 ld r16,Z+
 cpi r16,32
 brlo 1f
 rjmp .Lrow_bad
1:
 ld r17,Z+
 cpi r17,32
 brlo 1f
 rjmp .Lrow_bad
1:
 ld r24,Z
 cpi r24,14
 brlo 1f
 rjmp .Lrow_bad
1:
 adiw r26,12
 adiw r28,2
 ldi r22,61
 clr r23
.Lrow_scan:
 ld r24,X+
 ld r20,X+
 ld r21,X+
 ld r25,X+
 inc r24
 breq .Lrow_next
 cp r18,r24
 brlo .Lrow_next
 neg r24
 add r24,r18
 cp r24,r19
 brsh .Lrow_next
 cpi r25,9
 brlo .Lrow_next
 cpi r25,240
 brsh .Lrow_next
 sbrs r21,7
 rjmp 1f
 mov r0,r19
 dec r0
 sub r0,r24
 mov r24,r0
1:
 mov r0,r16
 cpi r19,16
 brne 1f
 sbrc r20,0
 mov r0,r17
 andi r20,254
 sbrc r24,3
 inc r20
1:
 sbrs r21,7
 rjmp 1f
 add r24,r18
 rjmp 2f
1:
 sub r24,r18
2:
 andi r24,7
 andi r21,227
 st Y+,r0
 st Y+,r20
 st Y+,r24
 st Y+,r21
 st Y+,r25
 inc r23
.Lrow_next:
 dec r22
 brne .Lrow_scan
 tst r23
 breq .Lrow_empty
 ldi r24,5
 mul r24,r23
 movw r24,r0
 clr r1
 adiw r24,2
 sub r28,r24
 sbc r29,r25
 ld r20,Z
 ldd r21,Z+1
 st Y+,r20
 st Y,r21
 rjmp .Lrow_return
.Lrow_empty:
 clr r24
 clr r25
 rjmp .Lrow_return
.Lrow_bad:
 ldi r24,255
 ldi r25,255
.Lrow_return:
 pop r29
 pop r28
 pop r17
 pop r16
 ret
.size PO_NativeRow_Foreground,.-PO_NativeRow_Foreground
