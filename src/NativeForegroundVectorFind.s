/* Exact FG62 key matcher. ABI: state24,key22,length20,eight-results18.
 * No static SRAM or speculative output. Checked IO and atomic final decode
 * use the reference epoch contract. The 20-byte match frame is released
 * before tail-calling FinishChecked, so it does not nest with decode locals. */
#include <avr/io.h>
.section .text.PO_NativeForegroundVector_Find,"ax",@progbits
.global PO_NativeForegroundVector_Find
.type PO_NativeForegroundVector_Find,@function
PO_NativeForegroundVector_Find:
 mov r0,r24
 or r0,r25
 breq .Lfind_null
 mov r0,r22
 or r0,r23
 breq .Lfind_null
 mov r0,r18
 or r0,r19
 breq .Lfind_null
 tst r21
 brne .Lfind_null
 cpi r20,9
 brlo .Lfind_null
 cpi r20,250
 brlo 1f
.Lfind_null:
 clr r24
 ret
1:
 .irp r,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,28,29
 push r\r
 .endr
 movw r2,r24
 movw r4,r22
 movw r6,r18
 mov r8,r20
 .rept 20
 push r1
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 adiw r28,1
 movw r30,r4
 ld r16,Z
 cpi r16,9
 brsh 1f
 rjmp .Lfind_zero
1:
 cpi r16,240
 brlo 1f
 rjmp .Lfind_zero
1:
 ldd r18,Z+1
 cpi r18,8
 brlo 1f
 rjmp .Lfind_zero
1:
 ldd r13,Z+2
 mov r18,r13
 subi r18,1
 cpi r18,61
 brlo 1f
 rjmp .Lfind_zero
1:
 mov r18,r13
 lsl r18
 lsl r18
 subi r18,-5
 cp r18,r8
 breq 1f
 rjmp .Lfind_zero
1:
 ldd r18,Z+3
 cpi r18,8
 brlo 1f
 rjmp .Lfind_zero
1:
 ldd r18,Z+4
 cpi r18,8
 brlo 1f
 rjmp .Lfind_zero
1:
 ldd r18,Z+7
 andi r18,28
 breq 1f
 rjmp .Lfind_zero
1:
 ldi r18,0xa7
 mov r10,r18
 .irp d,2,3,4
 ldd r18,Z+\d
 lsl r10
 adc r10,r1
 eor r10,r18
 .endr
 ldi r18,255
 mov r11,r18
 clr r12
 movw r26,r4
 adiw r26,5
.Lfind_key_loop:
 ld r18,X+
 cpi r18,32
 brlo 1f
 rjmp .Lfind_zero
1:
 lsl r10
 adc r10,r1
 eor r10,r18
 ld r18,X+
 lsl r10
 adc r10,r1
 eor r10,r18
 ld r18,X+
 sbrs r18,5
 rjmp 1f
 rjmp .Lfind_zero
1:
 lsl r10
 adc r10,r1
 eor r10,r18
 ld r18,X+
 mov r19,r16
 add r19,r18
 brcc 1f
 rjmp .Lfind_zero
1:
 cpi r19,240
 brlo 1f
 rjmp .Lfind_zero
1:
 cp r18,r11
 brsh 1f
 mov r11,r18
1:
 cp r12,r18
 brsh 1f
 mov r12,r18
1:
 lsl r10
 adc r10,r1
 eor r10,r18
 dec r13
 breq 1f
 rjmp .Lfind_key_loop
1:
 tst r11
 breq 1f
 rjmp .Lfind_zero
1:
 clr r18
 cpi r16,16
 brsh 1f
 ldi r18,16
 sub r18,r16
1:
 ldd r19,Z+3
 cp r18,r19
 breq 1f
 rjmp .Lfind_zero
1:
 add r16,r12
 clr r18
 cpi r16,233
 brlo 1f
 mov r18,r16
 subi r18,232
1:
 ldd r19,Z+4
 cp r18,r19
 breq 1f
 rjmp .Lfind_zero
1:
 movw r30,r2
 ldd r18,Z+12
 ldd r19,Z+13
 or r18,r19
 brne 1f
 rjmp .Lfind_zero
1:
 ldd r12,Z+14
 ldd r13,Z+15
 mov r0,r12
 or r0,r13
 brne 1f
 rjmp .Lfind_zero
1:
 ldd r18,Z+21
 tst r18
 breq 1f
 cpi r18,3
 breq 1f
 rjmp .Lfind_zero
1:
 std Z+21,r1
 call PO_NativeRowStorage_Epoch
 movw r30,r2
 std Z+20,r24
 ldd r18,Z+6
 dec r18
 and r10,r18
 mov r22,r10
 clr r23
 lsl r22
 rol r23
 subi r22,-24
 sbci r23,255
 movw r24,r2
 movw r20,r28
 ldi r18,2
 call PO_NativeForegroundVector_ReadChecked
 tst r24
 brne 1f
 rjmp .Lfind_zero
1:
 ld r10,Y
 ldd r11,Y+1
 ldi r18,2
 sub r8,r18
.Lfind_bucket:
 mov r0,r10
 or r0,r11
 brne 1f
 rjmp .Lfind_zero
1:
 mov r0,r12
 or r0,r13
 brne 1f
 rjmp .Lfind_format
1:
 ldi r18,1
 sub r12,r18
 sbc r13,r1
 movw r30,r2
 ldd r18,Z+8
 ldd r19,Z+9
 cp r10,r18
 cpc r11,r19
 brsh 1f
 rjmp .Lfind_format
1:
 ldd r18,Z+10
 ldd r19,Z+11
 sub r18,r10
 sbc r19,r11
 brcs .Lfind_bad_bucket
 tst r19
 brne 1f
 cpi r18,5
 brsh 1f
.Lfind_bad_bucket:
 rjmp .Lfind_format
1:
 movw r24,r2
 movw r22,r10
 movw r20,r28
 ldi r18,5
 call PO_NativeForegroundVector_ReadChecked
 tst r24
 brne 1f
 rjmp .Lfind_zero
1:
 ld r16,Y
 ldd r17,Y+1
 ldd r18,Y+2
 ldd r19,Y+3
 std Y+16,r18
 std Y+17,r19
 ldd r18,Y+4
 cpi r18,7
 brsh 1f
 rjmp .Lfind_format
1:
 cpi r18,248
 brlo 1f
 rjmp .Lfind_format
1:
 movw r30,r2
 ldd r20,Z+10
 ldd r21,Z+11
 sub r20,r10
 sbc r21,r11
 subi r20,5
 sbci r21,0
 cp r20,r18
 cpc r21,r1
 brsh 1f
 rjmp .Lfind_format
1:
 cp r18,r8
 brne .Lfind_next
 clr r14
.Lfind_compare_chunk:
 mov r15,r8
 sub r15,r14
 ldi r18,16
 cp r15,r18
 brlo 1f
 mov r15,r18
1:
 movw r22,r10
 subi r22,-5
 sbci r23,255
 add r22,r14
 adc r23,r1
 movw r24,r2
 movw r20,r28
 mov r18,r15
 call PO_NativeForegroundVector_ReadChecked
 tst r24
 breq .Lfind_zero
 movw r30,r4
 adiw r30,2
 add r30,r14
 adc r31,r1
 movw r26,r28
 mov r18,r15
.Lfind_compare_bytes:
 ld r19,X+
 ld r20,Z+
 cp r19,r20
 brne .Lfind_next
 dec r18
 brne .Lfind_compare_bytes
 add r14,r15
 cp r14,r8
 brlo .Lfind_compare_chunk
 movw r24,r2
 movw r22,r4
 ldd r20,Y+16
 ldd r21,Y+17
 movw r18,r6
 rjmp .Lfind_tail
.Lfind_next:
 movw r10,r16
 rjmp .Lfind_bucket
.Lfind_format:
 movw r30,r2
 ldi r18,1
 std Z+21,r18
.Lfind_zero:
 clr r24
 clr r26
 rjmp .Lfind_restore
.Lfind_tail:
 ldi r26,1
.Lfind_restore:
 .rept 20
 pop r0
 .endr
 .irp r,29,28,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2
 pop r\r
 .endr
 tst r26
 breq 1f
 jmp PO_NativeForegroundVector_FinishChecked
1:
 ret
.size PO_NativeForegroundVector_Find,.-PO_NativeForegroundVector_Find
