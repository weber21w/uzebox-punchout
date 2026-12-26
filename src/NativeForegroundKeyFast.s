/* One OAM pass when the full249-byte caller buffer is guaranteed. */
/* Translation-independent live OAM key; AVR C ABI, no static workspace. */
.text
.global PO_NativeForeground_Key
.type PO_NativeForeground_Key,@function
PO_NativeForeground_Key:
 tst r21
 brne .Lfg_fast_capacity
 cpi r20,249
 brsh .Lfg_fast_capacity
 jmp PO_NativeForeground_KeyBounded
.Lfg_fast_capacity:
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
 mov r0,r24
 or r0,r25
 brne 1f
 rjmp .Lfg_fast_bad
1:
 mov r0,r22
 or r0,r23
 brne 1f
 rjmp .Lfg_fast_bad
1:
 movw r30,r24
 movw r28,r22
 ld r26,Z+
 ld r27,Z+
 mov r0,r26
 or r0,r27
 brne 1f
 rjmp .Lfg_fast_bad
1:
 ld r18,Z+
 cpi r18,80
 brsh 1f
 rjmp .Lfg_fast_bad
1:
 cpi r18,224
 brlo 1f
 rjmp .Lfg_fast_bad
1:
 ld r19,Z+
 cpi r19,8
 breq 1f
 cpi r19,16
 breq 1f
 rjmp .Lfg_fast_bad
1:
 ld r24,Z+
 cpi r24,32
 brlo 1f
 rjmp .Lfg_fast_bad
1:
 mov r16,r24
 ld r24,Z+
 cpi r24,32
 brlo 1f
 rjmp .Lfg_fast_bad
1:
 mov r17,r24
 ld r24,Z
 cpi r24,14
 brlo 1f
 rjmp .Lfg_fast_bad
1:
 adiw r26,12
 movw r14,r28
 adiw r28,5
 clr r13
 ldi r24,239
 mov r12,r24
 ldi r24,9
 mov r11,r24
 ldi r24,61
 mov r10,r24
 mov r24,r18
 andi r24,7
 mov r8,r24
.Lfg_fast_scan:
 ld r24,X+
 ld r20,X+
 ld r21,X+
 ld r25,X+
 inc r24
 brne 1f
 rjmp .Lfg_fast_next
1:
 cp r18,r24
 brsh 1f
 rjmp .Lfg_fast_next
1:
 neg r24
 add r24,r18
 cp r24,r19
 brlo 1f
 rjmp .Lfg_fast_next
1:
 cpi r25,9
 brsh 1f
 rjmp .Lfg_fast_next
1:
 cpi r25,240
 brlo 1f
 rjmp .Lfg_fast_next
1:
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
 sbrs r21,7
 rjmp 1f
 add r24,r8
 rjmp 2f
1:
 sub r24,r8
2:
 andi r24,7
 tst r13
 brne 1f
 mov r23,r24
 sbrc r21,7
 neg r23
 andi r23,7
 mov r9,r23
1:
 inc r13
 cp r25,r12
 brsh 1f
 mov r12,r25
1:
 cp r11,r25
 brsh 1f
 mov r11,r25
1:
 lsl r24
 lsl r24
 andi r21,0xc3
 or r24,r21
 st Y+,r22
 st Y+,r20
 st Y+,r24
 st Y+,r25
.Lfg_fast_next:
 dec r10
 breq 1f
 rjmp .Lfg_fast_scan
1:
 tst r13
 brne 1f
 clr r24
 clr r25
 rjmp .Lfg_fast_return
1:
 movw r30,r14
 st Z+,r12
 st Z+,r9
 st Z+,r13
 ldi r24,16
 cp r12,r24
 brlo 1f
 clr r24
 rjmp 2f
1:
 sub r24,r12
2:
 st Z+,r24
 ldi r24,232
 cp r11,r24
 brsh 1f
 clr r24
 rjmp 2f
1:
 mov r24,r11
 subi r24,232
2:
 st Z+,r24
 mov r10,r13
.Lfg_fast_normalize:
 ldd r24,Z+2
 mov r22,r24
 andi r22,28
 mov r23,r9
 lsl r23
 lsl r23
 sbrc r24,7
 add r22,r23
 sbrs r24,7
 sub r22,r23
 andi r22,28
 andi r24,0xc3
 or r24,r22
 std Z+2,r24
 ldd r25,Z+3
 sub r25,r12
 std Z+3,r25
 adiw r30,4
 dec r13
 brne .Lfg_fast_normalize
 mov r24,r10
 lsl r24
 lsl r24
 subi r24,-5
 clr r25
 rjmp .Lfg_fast_return
.Lfg_fast_bad:
 ldi r24,255
 ldi r25,255
.Lfg_fast_return:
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
 ret
.size PO_NativeForeground_Key,.-PO_NativeForeground_Key

/* Preserve the public capacity/atomic-output contract for small buffers. */
#define PO_NativeForeground_Key PO_NativeForeground_KeyBounded
#include "NativeForegroundKey.s"
