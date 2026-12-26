/* FG64 fixed25 decoder. ABI matches FG62 Decode: state24,key22,raw20,
 * bytes18,to16. First pass validates IDs and placements before any output;
 * second pass writes all eight rotated results. No static SRAM/frame. */
.section .text.PO_NativeForegroundFixed_Decode,"ax",@progbits
.global PO_NativeForegroundFixed_Decode
.type PO_NativeForegroundFixed_Decode,@function
PO_NativeForegroundFixed_Decode:
 mov r0,r24
 or r0,r25
 breq .Lfd_null
 mov r0,r22
 or r0,r23
 breq .Lfd_null
 mov r0,r20
 or r0,r21
 breq .Lfd_null
 mov r0,r16
 or r0,r17
 breq .Lfd_null
 cpi r18,25
 breq 1f
.Lfd_null:
 clr r24
 ret
1:
 .irp r,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,28,29
 push r\r
 .endr
 movw r2,r24
 movw r4,r22
 movw r6,r20
 movw r8,r16
 movw r30,r2
 ldd r0,Z+21
 tst r0
 breq 1f
 rjmp .Lfd_zero
1:
 ldd r10,Z+12
 ldd r11,Z+13
 mov r0,r10
 or r0,r11
 brne 1f
 rjmp .Lfd_zero
1:
 ldd r12,Z+16
 ldd r13,Z+17
 cp r12,r10
 cpc r13,r11
 brlo 1f
 rjmp .Lfd_zero
1:
 ldd r18,Z+18
 subi r18,1
 cpi r18,16
 brlo 1f
 rjmp .Lfd_zero
1:
 movw r30,r4
 ld r18,Z
 cpi r18,9
 brsh 1f
 rjmp .Lfd_zero
1:
 cpi r18,240
 brlo 1f
 rjmp .Lfd_zero
1:
 subi r18,-8
 mov r14,r18
 clr r15
 ldd r16,Z+1
 cpi r16,8
 brlo 1f
 rjmp .Lfd_zero
1:
 movw r30,r6
 ld r17,Z+
 clr r18
 ldi r19,1
.Lfd_validate:
 lsr r17
 ld r20,Z+
 ld r21,Z+
 ld r22,Z+
 brcc .Lfd_validate_next
 cp r20,r10
 cpc r21,r11
 brlo 1f
 movw r30,r2
 ldi r18,1
 std Z+21,r18
 rjmp .Lfd_zero
1:
 ldi r24,88
 clr r25
 cp r20,r12
 cpc r21,r13
 breq .Lfd_validate_x
 movw r24,r14
 clr r23
 sbrc r22,7
 com r23
 add r24,r22
 adc r25,r23
.Lfd_validate_x:
 tst r25
 brne .Lfd_validate_next
 cpi r24,16
 brlo .Lfd_validate_next
 cpi r24,144
 brsh .Lfd_validate_next
 or r18,r19
.Lfd_validate_next:
 lsl r19
 brne .Lfd_validate
 tst r18
 breq .Lfd_zero
 /* Rotate canonical fine bits back into original fineY order. */
 mov r19,r16
 tst r19
 breq .Lfd_write_begin
.Lfd_rotate:
 lsr r18
 brcc 1f
 ori r18,128
1:
 dec r19
 brne .Lfd_rotate
.Lfd_write_begin:
 movw r30,r6
 ld r17,Z+
 clr r19
.Lfd_write:
 lsr r17
 ld r20,Z+
 ld r21,Z+
 ld r22,Z+
 brcc .Lfd_invalid
 ldi r24,88
 clr r25
 cp r20,r12
 cpc r21,r13
 breq .Lfd_write_x
 movw r24,r14
 clr r23
 sbrc r22,7
 com r23
 add r24,r22
 adc r25,r23
.Lfd_write_x:
 tst r25
 brne .Lfd_invalid
 cpi r24,16
 brlo .Lfd_invalid
 cpi r24,144
 brlo .Lfd_store
.Lfd_invalid:
 ldi r20,255
 ldi r21,255
 clr r24
.Lfd_store:
 mov r22,r19
 sub r22,r16
 andi r22,7
 mov r23,r22
 lsl r22
 add r22,r23
 movw r26,r8
 add r26,r22
 adc r27,r1
 st X+,r20
 st X+,r21
 st X,r24
 inc r19
 cpi r19,8
 brlo .Lfd_write
 mov r24,r18
 rjmp .Lfd_restore
.Lfd_zero:
 clr r24
.Lfd_restore:
 .irp r,29,28,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2
 pop r\r
 .endr
 ret
.size PO_NativeForegroundFixed_Decode,.-PO_NativeForegroundFixed_Decode
