.text
.global PO_NativeForeground_Events
.type PO_NativeForeground_Events,@function
PO_NativeForeground_Events:
 push r16
 push r17
 mov r0,r24
 or r0,r25
 breq .Lfe_bad
 mov r0,r22
 or r0,r23
 breq .Lfe_bad
 movw r30,r24
 ld r26,Z+
 ld r27,Z+
 mov r0,r26
 or r0,r27
 breq .Lfe_bad
 adiw r30,1
 ld r18,Z
 cpi r18,8
 breq 1f
 cpi r18,16
 brne .Lfe_bad
1:
 movw r16,r22
 movw r30,r16
 ldi r19,18
 clr r24
1:
 st Z+,r24
 dec r19
 brne 1b
 movw r30,r16
 ldi r24,1
 st Z,r24
 adiw r26,12
 ldi r20,61
.Lfe_next:
 ld r19,X+
 adiw r26,2
 ld r21,X+
 cpi r21,9
 brlo .Lfe_skip
 cpi r21,240
 brsh .Lfe_skip
 inc r19
 breq .Lfe_skip
 cpi r19,224
 brsh .Lfe_skip
 rcall .Lfe_mark
 subi r19,-8
 rcall .Lfe_mark
 cpi r18,16
 brne .Lfe_skip
 subi r19,-8
 rcall .Lfe_mark
.Lfe_skip:
 dec r20
 brne .Lfe_next
 ldi r24,1
 rjmp .Lfe_return
.Lfe_bad:
 clr r24
.Lfe_return:
 pop r17
 pop r16
 ret
.Lfe_mark:
 cpi r19,80
 brlo .Lfe_mark_done
 cpi r19,224
 brsh .Lfe_mark_done
 mov r22,r19
 subi r22,80
 mov r25,r22
 andi r25,7
 lsr r22
 lsr r22
 lsr r22
 movw r30,r16
 add r30,r22
 adc r31,r1
 ldi r24,1
 tst r25
 breq 2f
1:
 lsl r24
 dec r25
 brne 1b
2:
 ld r23,Z
 or r23,r24
 st Z,r23
.Lfe_mark_done:
 ret
.size PO_NativeForeground_Events,.-PO_NativeForeground_Events
