/* Generated from the v91 callback: same bounded FG input; phase1
 * streams straight into the checked ASM Push. Stream capacity is offset10.
 */
/* Bounded foreground prefetch and compact nine-byte staging callback.
 * ABI: plan25:24,y22,phase20,row19:18. Same v90 private plan layout.
 * Eight saved registers, three direct-read stack bytes; no persistent data.
 * The checked Visit/Stage caller owns immutable state and SPI admission.
 */
#include <avr/io.h>
.section .native_fg_fill,"ax",@progbits
.global PO_NativeFightStream_VisitAsm
.hidden PO_NativeFightStream_VisitAsm
.type PO_NativeFightStream_VisitAsm,@function

.macro plan_window fail
 lds r26,po_native_prepare_open
 tst r26
 breq \fail
 movw r30,r14
 ldd r26,Z+6
 lds r27,po_epoch
 cp r26,r27
 brne \fail
.endm

PO_NativeFightStream_VisitAsm:
 .irp reg,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 push r1
 push r1
 push r1
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 movw r14,r24
 movw r16,r18
 movw r30,r14
 ldd r24,Z+8
 cpi r24,3
 breq 1f
 rjmp .Lvisit_phase
1:
 ldd r24,Z+7
 tst r24
 breq 1f
 rjmp .Lvisit_phase
1:
 ldd r24,Z+9
 subi r24,lo8(-80)
 cp r24,r22
 breq 1f
 rjmp .Lvisit_phase
1:
 ld r12,Z
 ldd r13,Z+1
 tst r20
 breq .Lvisit_foreground
 rjmp .Lvisit_output

.Lvisit_foreground:
 ldd r24,Z+11
 andi r24,7
 cpi r24,7
 brne .Lvisit_cached
 movw r20,r28
 subi r20,lo8(-1)
 sbci r21,hi8(-1)
 ldi r18,3
 rcall .Lvisit_fg_address
 rcall .Lvisit_read
 tst r24
 brne 1f
 rjmp .Lvisit_return
1:
 movw r30,r28
 adiw r30,1
 rjmp .Lvisit_supply
.Lvisit_cached:
 rcall .Lvisit_input
 tst r24
 brne .Lvisit_input_ready
 /* r18=count, r22=rows, r21:r20=input tail. */
 ldi r19,144
 sub r19,r22
 cp r19,r18
 brsh 1f
 mov r18,r19
1:
 mov r19,r18
 lsl r18
 add r18,r19
 rcall .Lvisit_fg_address
 rcall .Lvisit_read
 tst r24
 brne 1f
 rjmp .Lvisit_return
1:
 rcall .Lvisit_input
.Lvisit_input_ready:
 mov r19,r24
 lsl r24
 add r24,r19
 add r20,r24
 adc r21,r1
 movw r30,r20
.Lvisit_supply:
 movw r26,r16
 ld r0,Z+
 st X+,r0
 ld r0,Z+
 st X+,r0
 st X+,r1
 st X,r1
 ld r0,Z
 movw r26,r16
 adiw r26,8
 st X,r0
 rjmp .Lvisit_good

/* Compute tail pointer, power-of-two count, current index and rows.
 * Outputs: input21:20,count18,index24,rows22. */
.Lvisit_input:
 movw r30,r14
 ldd r19,Z+11
 andi r19,7
 ldi r18,1
 tst r19
 breq 2f
1:
 lsl r18
 dec r19
 brne 1b
2:
 ldd r22,Z+9
 mov r24,r18
 dec r24
 and r24,r22
 movw r30,r12
 ldd r20,Z+2
 ldd r21,Z+3
 movw r30,r14
 ldd r19,Z+10
 add r20,r19
 adc r21,r1
 mov r19,r18
 lsl r19
 add r19,r18
 sub r20,r19
 sbc r21,r1
 ret

/* Foreground32-bit base + rows*3. Preserve data21:20 and length18. */
.Lvisit_fg_address:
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

.Lvisit_output:
 movw r24,r12
 movw r22,r16
 call PO_NativeDirectCommands_Push
 tst r24
 breq .Lstream_command_error
 plan_window .Lstream_command_error
 movw r30,r14
 ldd r24,Z+9
 inc r24
 std Z+9,r24
 rjmp .Lvisit_good
.Lstream_command_error:
 ldi r24,6
 rjmp .Lvisit_fail

/* IO admission checks preserve argument registers. A post-transfer expiry
 * takes precedence over a provider failure, as in the C helper. */
.Lvisit_read:
 plan_window .Lvisit_io_window
 call PO_NativeSourceCache_Read
 rjmp .Lvisit_io_done
.Lvisit_write:
 plan_window .Lvisit_io_window
 call PO_NativeSourceCache_Write
.Lvisit_io_done:
 plan_window .Lvisit_io_window
 tst r24
 breq .Lvisit_io_error
 ldi r24,1
 ret
.Lvisit_io_window:
 ldi r24,2
 rjmp .Lvisit_io_fail
.Lvisit_io_error:
 ldi r24,3
.Lvisit_io_fail:
 movw r30,r14
 std Z+7,r24
 std Z+8,r1
 clr r24
 ret
.Lvisit_phase:
 ldi r24,4
 rjmp .Lvisit_fail
.Lvisit_row:
 ldi r24,5
 rjmp .Lvisit_fail
.Lvisit_format:
 ldi r24,1
.Lvisit_fail:
 movw r30,r14
 std Z+7,r24
 std Z+8,r1
 clr r24
 rjmp .Lvisit_return
.Lvisit_good:
 ldi r24,1
.Lvisit_return:
 pop r0
 pop r0
 pop r0
 .irp reg,29,28,17,16,15,14,13,12
 pop r\reg
 .endr
 ret
.size PO_NativeFightStream_VisitAsm,.-PO_NativeFightStream_VisitAsm
