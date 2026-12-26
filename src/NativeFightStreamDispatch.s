/* Exact streaming callback, ABI context24,y22,phase20,row18.
 * Cached phase0 is a leaf. Prefetch saves context/row pairs plus2 address
 * bytes; direct3-byte reads use3 local bytes. Phase1 saves only context.
 * Same phase/error/row order, table partitions, IO/error priorities and
 * checked Push as v97. No extra static/caller/SPI allocation. */
#include <avr/io.h>
.section .native_fg_fill,"ax",@progbits
.global PO_NativeFightStream_VisitAsm
.hidden PO_NativeFightStream_VisitAsm
.type PO_NativeFightStream_VisitAsm,@function
PO_NativeFightStream_VisitAsm:
 movw r30,r24
 ldd r26,Z+8
 cpi r26,3
 brne .Ldispatch_phase
 ldd r26,Z+7
 tst r26
 brne .Ldispatch_phase
 ldd r26,Z+9
 subi r26,lo8(-80)
 cp r26,r22
 brne .Ldispatch_phase
 tst r20
 breq 1f
 rjmp .Ldispatch_output
1:
 ldd r20,Z+11
 andi r20,7
 cpi r20,7
 brne 1f
 rjmp .Ldispatch_direct
1:
 ldi r21,1
 tst r20
 breq 2f
1:
 lsl r21
 dec r20
 brne 1b
2:
 ldd r22,Z+9
 mov r20,r21
 dec r20
 and r20,r22
 ld r26,Z
 ldd r27,Z+1
 ldd r23,Z+10
 movw r30,r26
 ldd r26,Z+2
 ldd r27,Z+3
 add r26,r23
 adc r27,r1
 mov r23,r21
 lsl r23
 add r23,r21
 sub r26,r23
 sbc r27,r1
 tst r20
 breq .Ldispatch_prefetch
 ldi r23,3
 mul r20,r23
 add r26,r0
 adc r27,r1
 clr r1
 clr r0
 rjmp .Ldispatch_supply
.Ldispatch_phase:
 ldi r24,4
 std Z+7,r24
 std Z+8,r1
 clr r24
 ret
.Ldispatch_prefetch:
 .irp reg,14,15,16,17
 push r\reg
 .endr
 movw r14,r24
 movw r16,r18
 push r26
 push r27
 ldi r18,144
 sub r18,r22
 cp r18,r21
 brsh 1f
 mov r21,r18
1:
 mov r18,r21
 lsl r18
 add r18,r21
 movw r20,r26
 rcall .Ldispatch_fg_address
 rcall .Ldispatch_read
 pop r27
 pop r26
 tst r24
 breq .Ldispatch_return4
 movw r18,r16
 ldi r24,1
 mov r0,r24
 rjmp .Ldispatch_supply
.Ldispatch_direct:
 .irp reg,14,15,16,17
 push r\reg
 .endr
 movw r14,r24
 movw r16,r18
 .rept 3
 push r1
 .endr
 in r20,_SFR_IO_ADDR(SPL)
 in r21,_SFR_IO_ADDR(SPH)
 subi r20,lo8(-1)
 sbci r21,hi8(-1)
 ldi r18,3
 rcall .Ldispatch_fg_address
 rcall .Ldispatch_read
 tst r24
 breq .Ldispatch_return3
 in r26,_SFR_IO_ADDR(SPL)
 in r27,_SFR_IO_ADDR(SPH)
 adiw r26,1
 movw r18,r16
 ldi r24,2
 mov r0,r24
.Ldispatch_supply:
 movw r30,r18
 ld r24,X+
 st Z+,r24
 ld r24,X+
 st Z+,r24
 st Z+,r1
 st Z+,r1
 adiw r30,4
 ld r24,X
 st Z,r24
 ldi r24,1
 tst r0
 breq .Ldispatch_leaf_return
 mov r25,r0
 cpi r25,2
 breq .Ldispatch_return3
.Ldispatch_return4:
 .irp reg,17,16,15,14
 pop r\reg
 .endr
.Ldispatch_leaf_return:
 ret
.Ldispatch_return3:
 .rept 3
 pop r0
 .endr
 rjmp .Ldispatch_return4
.Ldispatch_output:
 push r14
 push r15
 movw r14,r24
 movw r22,r18
 ld r24,Z
 ldd r25,Z+1
 call PO_NativeDirectCommands_Push
 tst r24
 breq .Ldispatch_command_error
 lds r26,po_native_prepare_open
 tst r26
 breq .Ldispatch_command_error
 movw r30,r14
 ldd r26,Z+6
 lds r27,po_epoch
 cp r26,r27
 brne .Ldispatch_command_error
 ldd r24,Z+9
 inc r24
 std Z+9,r24
 ldi r24,1
 rjmp .Ldispatch_return2
.Ldispatch_command_error:
 movw r30,r14
 ldi r24,6
 std Z+7,r24
 std Z+8,r1
 clr r24
.Ldispatch_return2:
 pop r15
 pop r14
 ret
/* FG32 + row*3. Preserves caller destination20/21 and length18. */
.Ldispatch_fg_address:
 movw r30,r14
 ldd r19,Z+9
 ldd r26,Z+2
 ldd r27,Z+3
 ld r22,X+
 ld r23,X+
 ld r24,X+
 ld r25,X
 ldi r26,3
 mul r19,r26
 add r22,r0
 adc r23,r1
 clr r1
 adc r24,r1
 adc r25,r1
 ret
/* Same pre/post window precedence and provider-error code as v97. */
.macro dispatch_window fail
 lds r26,po_native_prepare_open
 tst r26
 breq \fail
 movw r30,r14
 ldd r26,Z+6
 lds r27,po_epoch
 cp r26,r27
 brne \fail
.endm
.Ldispatch_read:
 dispatch_window .Ldispatch_io_window
 call PO_NativeSourceCache_Read
 dispatch_window .Ldispatch_io_window
 tst r24
 breq .Ldispatch_io_error
 ldi r24,1
 ret
.Ldispatch_io_window:
 ldi r24,2
 rjmp .Ldispatch_io_fail
.Ldispatch_io_error:
 ldi r24,3
.Ldispatch_io_fail:
 movw r30,r14
 std Z+7,r24
 std Z+8,r1
 clr r24
 ret
.size PO_NativeFightStream_VisitAsm,.-PO_NativeFightStream_VisitAsm
