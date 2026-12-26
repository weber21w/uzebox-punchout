/* FG62 vector decode. Two passes keep malformed/no-selection output atomic.
 * C ABI: state24, key22, payload20, bytes18, destination16. */
.text
.global PO_NativeForegroundVector_Decode
.type PO_NativeForegroundVector_Decode,@function
PO_NativeForegroundVector_Decode:
 push r2
 push r3
 push r4
 push r5
 push r6
 push r7
 push r8
 push r9
 push r10
 push r11
 push r12
 push r13
 push r14
 push r15
 push r16
 push r17
 push r28
 push r29
 push r24
 push r25
 mov r0,r24
 or r0,r25
 brne 1f
 rjmp .Lfv_invalid
1:
 mov r0,r22
 or r0,r23
 brne 1f
 rjmp .Lfv_invalid
1:
 mov r0,r20
 or r0,r21
 brne 1f
 rjmp .Lfv_invalid
1:
 mov r0,r16
 or r0,r17
 brne 1f
 rjmp .Lfv_invalid
1:
 cpi r18,4
 brsh 1f
 rjmp .Lfv_invalid
1:
 cpi r18,28
 brlo 1f
 rjmp .Lfv_invalid
1:
 movw r2,r16
 movw r28,r20
 movw r30,r24
 ldd r0,Z+21
 tst r0
 breq 1f
 rjmp .Lfv_invalid
1:
 ldd r4,Z+12
 ldd r5,Z+13
 mov r0,r4
 or r0,r5
 brne 1f
 rjmp .Lfv_invalid
1:
 ldd r6,Z+16
 ldd r7,Z+17
 cp r6,r4
 cpc r7,r5
 brlo 1f
 rjmp .Lfv_invalid
1:
 ldd r15,Z+18
 mov r24,r15
 cpi r24,1
 brsh 1f
 rjmp .Lfv_invalid
1:
 cpi r24,17
 brlo 1f
 rjmp .Lfv_invalid
1:
 movw r30,r22
 ld r16,Z
 ldd r17,Z+1
 cpi r16,9
 brsh 1f
 rjmp .Lfv_invalid
1:
 cpi r16,240
 brlo 1f
 rjmp .Lfv_invalid
1:
 cpi r17,8
 brlo 1f
 rjmp .Lfv_invalid
1:
 mov r24,r18
 subi r24,3
 mov r11,r24
 ld r12,Y
 tst r12
 brne 1f
 rjmp .Lfv_format
1:
 ldd r22,Y+1
 mov r24,r22
 andi r24,224
 breq 1f
 rjmp .Lfv_format
1:
 mov r24,r22
 andi r24,15
 cpi r24,9
 brlo 1f
 rjmp .Lfv_format
1:
 mov r14,r24
 ldd r18,Y+2
.Lfv_rewind:
 movw r30,r28
 adiw r30,3
 ld r12,Y
 clr r8
 clr r9
 mov r10,r11
 clr r20
 clr r21
 clr r19
 clr r23
 sbrs r22,4
 rjmp .Lfv_row
 mov r26,r15
 rcall .Lfv_bits
 brcc 1f
 rjmp .Lfv_format
1:
 movw r20,r24
.Lfv_row:
 sbrs r12,0
 rjmp .Lfv_row_next
 sbrc r22,4
 rjmp .Lfv_have_id
 mov r26,r15
 rcall .Lfv_bits
 brcc 1f
 rjmp .Lfv_format
1:
 movw r20,r24
.Lfv_have_id:
 mov r26,r14
 rcall .Lfv_bits
 brcc 1f
 rjmp .Lfv_format
1:
 cp r20,r4
 cpc r21,r5
 brlo 1f
 rjmp .Lfv_format
1:
 add r24,r18
 adc r25,r1
 sbrc r18,7
 dec r25
 tst r25
 breq .Lfv_origin_positive
 cpi r25,255
 breq 1f
 rjmp .Lfv_format
1:
 sbrs r24,7
 rjmp .Lfv_format
 rjmp .Lfv_origin_ok
.Lfv_origin_positive:
 sbrc r24,7
 rjmp .Lfv_format
.Lfv_origin_ok:
 cp r20,r6
 cpc r21,r7
 brne .Lfv_position
 ldi r24,88
 clr r25
 rjmp .Lfv_position_ok
.Lfv_position:
 add r24,r16
 adc r25,r1
 adiw r24,8
 tst r25
 breq 1f
 rjmp .Lfv_row_next
1:
 cpi r24,16
 brsh 1f
 rjmp .Lfv_row_next
1:
 cpi r24,144
 brlo 1f
 rjmp .Lfv_row_next
1:
.Lfv_position_ok:
 mov r25,r19
 sub r25,r17
 andi r25,7
 mov r27,r25
 ldi r26,1
 tst r25
 breq 2f
1:
 lsl r26
 dec r25
 brne 1b
2:
 or r23,r26
 sbrs r22,7
 rjmp .Lfv_row_next
 mov r0,r24
 mov r25,r27
 lsl r25
 add r25,r27
 movw r26,r2
 add r26,r25
 adc r27,r1
 st X+,r20
 st X+,r21
 st X,r0
.Lfv_row_next:
 lsr r12
 inc r19
 cpi r19,8
 breq 1f
 rjmp .Lfv_row
1:
 tst r10
 breq 1f
 rjmp .Lfv_format
1:
 tst r8
 breq 1f
 rjmp .Lfv_format
1:
 sbrc r22,7
 rjmp .Lfv_success
 tst r23
 brne 1f
 rjmp .Lfv_invalid
1:
 mov r13,r23
 ori r22,128
 movw r26,r2
 ldi r24,8
 ldi r25,255
1:
 st X+,r25
 st X+,r25
 st X+,r1
 dec r24
 brne 1b
 rjmp .Lfv_rewind
.Lfv_success:
 mov r24,r13
 rjmp .Lfv_return
.Lfv_format:
 pop r31
 pop r30
 ldi r24,1
 std Z+21,r24
 clr r24
 rjmp .Lfv_restore
.Lfv_invalid:
 clr r24
.Lfv_return:
 pop r0
 pop r0
.Lfv_restore:
 pop r29
 pop r28
 pop r17
 pop r16
 pop r15
 pop r14
 pop r13
 pop r12
 pop r11
 pop r10
 pop r9
 pop r8
 pop r7
 pop r6
 pop r5
 pop r4
 pop r3
 pop r2
 ret

/* Width r26, result r24:r25; carry on truncated input. Private state is
 * byte r8, remaining bits r9, remaining bytes r10, input pointer Z. */
.Lfv_bits:
 clr r24
 clr r25
 mov r0,r26
 tst r26
 breq .Lfv_bits_ok
.Lfv_bit_next:
 tst r9
 brne 1f
 tst r10
 breq .Lfv_bits_bad
 ld r8,Z+
 dec r10
 ldi r27,8
 mov r9,r27
1:
 lsr r8
 ror r25
 ror r24
 dec r9
 dec r26
 brne .Lfv_bit_next
 ldi r27,16
 sub r27,r0
 breq .Lfv_bits_ok
1:
 lsr r25
 ror r24
 dec r27
 brne 1b
.Lfv_bits_ok:
 cp r1,r1
 ret
.Lfv_bits_bad:
 cp r1,r15
 ret
.size PO_NativeForegroundVector_Decode,.-PO_NativeForegroundVector_Decode
