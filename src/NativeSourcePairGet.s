/* DP66 sealed lookup/fill/pin. ABI: Pair24,ID23:20,output19:18.
 * Same42-byte pair/20-byte cache prefix/448-byte chain workspace. Six saved
 * bytes, no local/static buffer. The miss calls the unchanged C fill policy.
 */
.macro GET_ADMITTED
 movw r30,r12
 lds r0,po_native_prepare_open
 tst r0
 brne 1f
 rjmp .Lget_window
1:
 lds r18,po_epoch
 ldd r0,Z+16
 cp r18,r0
 breq 1f
 rjmp .Lget_window
1:
 ldd r18,Z+40
 cpi r18,2
 brlo 1f
 rjmp .Lget_window
1:
 ldd r19,Z+41
 eor r19,r18
 cpi r19,1
 breq 1f
 rjmp .Lget_window
1:
 lds r19,po_native_source_front
 cp r18,r19
 breq 1f
 rjmp .Lget_window
1:
.endm
.section .text.PO_NativeSourcePair_Get,"ax",@progbits
.global PO_NativeSourcePair_Get
.type PO_NativeSourcePair_Get,@function
PO_NativeSourcePair_Get:
 mov r0,r24
 or r0,r25
 brne 1f
 clr r24
 ret
1:
 mov r0,r18
 or r0,r19
 brne 1f
 clr r24
 ret
1:
 push r12
 push r13
 push r14
 push r15
 push r16
 push r17
 movw r12,r24
 movw r14,r18
 movw r16,r20
 movw r30,r12
 ldd r0,Z+17
 tst r0
 breq 1f
 rjmp .Lget_zero
1:
 ldd r18,Z+18
 cpi r18,2
 breq .Lget_phase_ok
 cpi r18,3
 breq .Lget_phase_ok
 ldi r18,5
 rjmp .Lget_error
.Lget_phase_ok:
 mov r0,r22
 or r0,r23
 breq 1f
 rjmp .Lget_format
1:
 ld r26,Z
 ldd r27,Z+1
 adiw r26,10
 ld r20,X+
 ld r21,X
 cp r16,r20
 cpc r17,r21
 brlo 1f
 rjmp .Lget_format
1:
 GET_ADMITTED
 ldd r26,Z+2
 ldd r27,Z+3
 mov r18,r16
 swap r18
 andi r18,15
 eor r18,r16
 mov r19,r17
 swap r19
 andi r19,15
 eor r18,r19
 eor r18,r17
 andi r18,15
 movw r30,r26
 subi r30,lo8(-(288))
 sbci r31,hi8(-(288))
 add r30,r18
 adc r31,r1
 ld r22,Z
 ldi r23,145
.Lget_chain:
 cpi r22,255
 brne 1f
 rjmp .Lget_miss
1:
 cpi r22,144
 brlo 1f
 rjmp .Lget_format
1:
 dec r23
 brne 1f
 rjmp .Lget_format
1:
 mov r30,r22
 clr r31
 lsl r30
 rol r31
 add r30,r26
 adc r31,r27
 ld r0,Z
 cp r0,r16
 brne .Lget_next
 ldd r20,Z+1
 andi r20,127
 cp r20,r17
 breq .Lget_pin
.Lget_next:
 movw r30,r26
 subi r30,lo8(-(304))
 sbci r31,hi8(-(304))
 add r30,r22
 adc r31,r1
 ld r22,Z
 rjmp .Lget_chain
.Lget_miss:
 movw r24,r12
 movw r22,r16
 call PO_NativeSourcePair_FillSlot
 tst r24
 brne 1f
 rjmp .Lget_zero
1:
 mov r22,r24
 dec r22
 movw r30,r12
 ldd r26,Z+2
 ldd r27,Z+3
 mov r30,r22
 clr r31
 lsl r30
 rol r31
 add r30,r26
 adc r31,r27
.Lget_pin:
 st Z,r16
 mov r20,r17
 ori r20,128
 std Z+1,r20
 GET_ADMITTED
 ldi r18,22
 mul r22,r18
 ldd r20,Z+4
 ldd r21,Z+5
 ldd r22,Z+6
 ldd r23,Z+7
 add r20,r0
 adc r21,r1
 clr r1
 adc r22,r1
 adc r23,r1
 movw r26,r14
 st X+,r20
 st X+,r21
 st X+,r22
 st X,r23
 ldi r24,1
 rjmp .Lget_return
.Lget_format:
 ldi r18,1
 rjmp .Lget_error
.Lget_window:
 ldi r18,3
.Lget_error:
 movw r30,r12
 std Z+17,r18
 std Z+18,r1
.Lget_zero:
 clr r24
.Lget_return:
 pop r17
 pop r16
 pop r15
 pop r14
 pop r13
 pop r12
 ret
.size PO_NativeSourcePair_Get,.-PO_NativeSourcePair_Get
