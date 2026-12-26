/* Exact checked FG62/64 logical read. ABI: state24,offset22,dest20,count18.
 * State must be stable/initialized as in the C reference. Full32-bit address
 * addition, bank-contained boundary checks, and pre/post epoch fences. */
.section .text.PO_NativeForegroundVector_ReadChecked,"ax",@progbits
.global PO_NativeForegroundVector_ReadChecked
.type PO_NativeForegroundVector_ReadChecked,@function
PO_NativeForegroundVector_ReadChecked:
 .irp r,8,9,10,11,12,13,14,15,16,17
 push r\r
 .endr
 movw r16,r24
 movw r12,r20
 mov r14,r18
 movw r30,r16
 tst r18
 brne 1f
 rjmp .Lfr_format
1:
 ldd r24,Z+4
 ldd r25,Z+5
 cp r22,r24
 cpc r23,r25
 brlo 1f
 rjmp .Lfr_format
1:
 sub r24,r22
 sbc r25,r23
 cp r24,r18
 cpc r25,r1
 brsh 1f
 rjmp .Lfr_format
1:
 ld r8,Z
 ldd r9,Z+1
 ldd r10,Z+2
 ldd r11,Z+3
 add r8,r22
 adc r9,r23
 adc r10,r1
 adc r11,r1
 tst r11
 breq 1f
 rjmp .Lfr_format
1:
 mov r24,r10
 cpi r24,2
 brlo 1f
 rjmp .Lfr_format
1:
 movw r24,r8
 add r24,r18
 adc r25,r1
 brcc .Lfr_range_ok
 or r24,r25
 breq .Lfr_range_ok
 rjmp .Lfr_format
.Lfr_range_ok:
 ldd r15,Z+20
 call PO_NativeRowStorage_Epoch
 cp r15,r24
 breq 1f
 rjmp .Lfr_interrupted
1:
 movw r22,r8
 movw r24,r10
 movw r20,r12
 mov r18,r14
 call PO_NativeRowStorage_ReadPhysical
 mov r14,r24
 call PO_NativeRowStorage_Epoch
 cp r15,r24
 brne .Lfr_interrupted
 tst r14
 breq .Lfr_io
 ldi r24,1
 rjmp .Lfr_return
.Lfr_format:
 ldi r18,1
 rjmp .Lfr_fail
.Lfr_io:
 ldi r18,2
 rjmp .Lfr_fail
.Lfr_interrupted:
 ldi r18,3
.Lfr_fail:
 movw r30,r16
 std Z+21,r18
 clr r24
.Lfr_return:
 .irp r,17,16,15,14,13,12,11,10,9,8
 pop r\r
 .endr
 ret
.size PO_NativeForegroundVector_ReadChecked,.-PO_NativeForegroundVector_ReadChecked
