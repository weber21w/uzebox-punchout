/* Translation-independent live OAM key; AVR C ABI, no static workspace. */
.text
.global PO_NativeForeground_Key
.type PO_NativeForeground_Key,@function
PO_NativeForeground_Key:
 push r8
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
 mov r0,r24
 or r0,r25
 brne 1f
 rjmp .Lfg_bad
1:
 mov r0,r22
 or r0,r23
 brne 1f
 rjmp .Lfg_bad
1:
 movw r30,r24
 movw r28,r22
 ld r26,Z+
 ld r27,Z+
 mov r0,r26
 or r0,r27
 brne 1f
 rjmp .Lfg_bad
1:
 ld r18,Z+
 cpi r18,80
 brsh 1f
 rjmp .Lfg_bad
1:
 cpi r18,224
 brlo 1f
 rjmp .Lfg_bad
1:
 ld r19,Z+
 cpi r19,8
 breq 1f
 cpi r19,16
 breq 1f
 rjmp .Lfg_bad
1:
 ld r24,Z+
 cpi r24,32
 brlo 1f
 rjmp .Lfg_bad
1:
 mov r16,r24
 ld r24,Z+
 cpi r24,32
 brlo 1f
 rjmp .Lfg_bad
1:
 mov r17,r24
 ld r24,Z
 cpi r24,14
 brlo 1f
 rjmp .Lfg_bad
1:
 adiw r26,12
 movw r14,r26
 clr r13
 ldi r24,239
 mov r12,r24
 ldi r24,9
 mov r11,r24
 ldi r24,61
 mov r10,r24
.Lfg_count:
 ld r24,X+
 adiw r26,1
 ld r22,X+
 ld r25,X+
 inc r24
 breq .Lfg_count_next
 cp r18,r24
 brlo .Lfg_count_next
 neg r24
 add r24,r18
 cp r24,r19
 brsh .Lfg_count_next
 cpi r25,9
 brlo .Lfg_count_next
 cpi r25,240
 brsh .Lfg_count_next
 tst r13
 brne 3f
 mov r23,r18
 andi r23,7
 sbrs r22,7
 rjmp 1f
 mov r0,r19
 dec r0
 sub r0,r24
 mov r24,r0
 add r24,r23
 neg r24
 rjmp 2f
1:
 sub r24,r23
2:
 andi r24,7
 mov r8,r24
3:
 inc r13
 cp r25,r12
 brsh 1f
 mov r12,r25
1:
 cp r11,r25
 brsh .Lfg_count_next
 mov r11,r25
.Lfg_count_next:
 dec r10
 brne .Lfg_count
 tst r13
 brne 1f
 clr r24
 clr r25
 rjmp .Lfg_return
1:
 mov r24,r13
 lsl r24
 lsl r24
 subi r24,-5
 clr r25
 cp r20,r24
 cpc r21,r25
 brsh 1f
 rjmp .Lfg_bad
1:
 st Y+,r12
 st Y+,r8
 st Y+,r13
 ldi r24,16
 cp r12,r24
 brlo 1f
 clr r24
 rjmp 2f
1:
 sub r24,r12
2:
 st Y+,r24
 ldi r24,232
 cp r11,r24
 brsh 1f
 clr r24
 rjmp 2f
1:
 mov r24,r11
 subi r24,232
2:
 st Y+,r24
 movw r26,r14
 ldi r24,61
 mov r10,r24
.Lfg_emit:
 ld r24,X+
 ld r20,X+
 ld r21,X+
 ld r25,X+
 inc r24
 breq .Lfg_emit_next
 cp r18,r24
 brlo .Lfg_emit_next
 neg r24
 add r24,r18
 cp r24,r19
 brsh .Lfg_emit_next
 cpi r25,9
 brlo .Lfg_emit_next
 cpi r25,240
 brsh .Lfg_emit_next
 sbrs r21,7
 rjmp 1f
 mov r0,r19
 dec r0
 sub r0,r24
 mov r24,r0
1:
 mov r22,r16
 cpi r19,16
 brne 1f
 sbrc r20,0
 mov r22,r17
 andi r20,254
 sbrc r24,3
 inc r20
1:
 mov r23,r18
 andi r23,7
 sbrc r21,7
 rjmp 1f
 sub r24,r23
 rjmp 2f
1:
 add r24,r23
2:
 sbrc r21,7
 rjmp 1f
 sub r24,r8
 rjmp 2f
1:
 add r24,r8
2:
 andi r24,7
 lsl r24
 lsl r24
 andi r21,0xc3
 or r24,r21
 sub r25,r12
 st Y+,r22
 st Y+,r20
 st Y+,r24
 st Y+,r25
.Lfg_emit_next:
 dec r10
 brne .Lfg_emit
 mov r24,r13
 lsl r24
 lsl r24
 subi r24,-5
 clr r25
 rjmp .Lfg_return
.Lfg_bad:
 ldi r24,255
 ldi r25,255
.Lfg_return:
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
 pop r8
 ret
.size PO_NativeForeground_Key,.-PO_NativeForeground_Key
