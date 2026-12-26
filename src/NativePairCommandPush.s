/* Retained/zero-source row coordinator. C ABI: state=r25:r24,row=r23:r22.
 * Validate the same complete input/phase/window contract as the C reference,
 * pin retained sources, emit the skewed command and advance actors/Y. Cold
 * misses call the checked metadata adapter without redoing coordination.
 * Five temporary bytes and six saved registers are used. */
#include <avr/io.h>
/* Pair-only owner guard. Preserve semantic ID r20:r23 and both saved
 * input pointers. A failed/stale cohort must not enqueue even a RAM row. */
.macro PAIR_OWNER_CHECK
 movw r30,r14
 ld r26,Z
 ldd r27,Z+1
 mov r0,r26
 or r0,r27
 brne 1f
 rjmp .Lpush_window
1:
 adiw r26,40
 ld r18,X+
 ld r19,X
 cpi r18,2
 brlo 1f
 rjmp .Lpush_window
1:
 eor r19,r18
 cpi r19,1
 breq 1f
 rjmp .Lpush_window
1:
 lds r19,po_native_source_front
 cp r18,r19
 breq 1f
 rjmp .Lpush_window
1:
 movw r30,r14
.endm
.section .text.PO_NativeDirectCommands_Push,"ax",@progbits
.global PO_NativeDirectCommands_Push
.type PO_NativeDirectCommands_Push,@function
PO_NativeDirectCommands_Push:
 mov r0,r24
 or r0,r25
 brne 1f
 clr r24
 ret
1:
 mov r0,r22
 or r0,r23
 brne 1f
 clr r24
 ret
1:
 push r14
 push r15
 push r16
 push r17
 push r28
 push r29
 movw r14,r24
 movw r16,r22
 push r1
 push r1
 push r1
 push r1
 push r1
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 ldi r18,21
 std Y+5,r18
 movw r30,r14
 ldd r0,Z+42
 tst r0
 breq 1f
 rjmp .Lpush_phase
1:
 ldd r18,Z+43
 cpi r18,1
 breq 1f
 rjmp .Lpush_phase
1:
 ldd r18,Z+44
 cpi r18,144
 brlo 1f
 rjmp .Lpush_format
1:
 ld r26,Z
 ldd r27,Z+1
 ld r30,X+
 ld r31,X
 adiw r30,10
 ld r18,Z+
 ld r19,Z
 movw r30,r16
 ld r20,Z
 ldd r21,Z+1
 ldd r22,Z+2
 ldd r23,Z+3
 mov r0,r22
 or r0,r23
 breq 1f
 rjmp .Lpush_format
1:
 cp r20,r18
 cpc r21,r19
 brlo 1f
 rjmp .Lpush_format
1:
 ldd r18,Z+8
 subi r18,16
 cpi r18,128
 brlo 1f
 rjmp .Lpush_format
1:
 ldd r18,Z+4
 ldd r19,Z+5
 mov r0,r18
 or r0,r19
 brne 1f
 rjmp .Lpush_format
1:
 andi r19,192
 breq 1f
 rjmp .Lpush_format
1:
 ldd r18,Z+6
 ldd r19,Z+7
 mov r0,r18
 or r0,r19
 brne 1f
 rjmp .Lpush_format
1:
 sbrs r19,7
 rjmp 1f
 rjmp .Lpush_format
1:
 PAIR_OWNER_CHECK
 lds r0,po_native_prepare_open
 tst r0
 brne 1f
 rjmp .Lpush_window
1:
 lds r18,po_epoch
 ldd r0,Z+41
 cp r18,r0
 breq 1f
 rjmp .Lpush_window
1:
 ldd r18,Z+10
 ldd r19,Z+11
 cp r20,r18
 cpc r21,r19
 brne 1f
 rjmp .Lpush_zero
1:
 ld r24,Z
 ldd r25,Z+1
 movw r18,r28
 subi r18,lo8(-(1))
 sbci r19,hi8(-(1))
 call PO_NativeSourceCache_ProbeAsm
 cpi r24,2
 brne 1f
 rjmp .Lpush_source_ready
1:
 cpi r24,1
 breq 1f
 rjmp .Lpush_cache
1:
 movw r30,r14
 ld r26,Z
 ldd r27,Z+1
 adiw r26,12
 ld r0,X+
 std Y+1,r0
 ld r0,X+
 std Y+2,r0
 ld r0,X+
 std Y+3,r0
 ld r0,X
 std Y+4,r0
 movw r24,r14
 movw r22,r16
 movw r20,r28
 subi r20,lo8(-(1))
 sbci r21,hi8(-(1))
 movw r18,r28
 subi r18,lo8(-(5))
 sbci r19,hi8(-(5))
 call PO_NativeDirectCommands_PlanMiss
 tst r24
 brne 1f
 rjmp .Lpush_return
1:
 cpi r24,2
 brne .Lpush_source_ready
 /* Unresolved OP holds its ID temporarily; Finish patches every pending
  * word before publication. The final complete-source trim is already21. */
 movw r30,r16
 ld r0,Z
 std Y+1,r0
 ldd r0,Z+1
 std Y+2,r0
 ldd r18,Z+8
 subi r18,16
 std Y+3,r18
 movw r30,r14
 ldd r18,Z+44
 mov r19,r18
 andi r19,7
 lsr r18
 lsr r18
 lsr r18
 ldi r20,1
 tst r19
 breq .Lpush_pending_bit
.Lpush_pending_shift:
 lsl r20
 dec r19
 brne .Lpush_pending_shift
.Lpush_pending_bit:
 adiw r30,23
 add r30,r18
 adc r31,r1
 ld r0,Z
 or r0,r20
 st Z,r0
 rjmp .Lpush_encoded_ready
.Lpush_zero:
 ld r26,Z
 ldd r27,Z+1
 adiw r26,12
 ld r0,X+
 std Y+1,r0
 ld r0,X+
 std Y+2,r0
 ld r0,X+
 std Y+3,r0
 ld r0,X
 std Y+4,r0
.Lpush_source_ready:
 movw r30,r16
 ldd r20,Z+8
 subi r20,16
 ldd r18,Y+3
 bst r18,0
 bld r20,7
 std Y+3,r20
.Lpush_encoded_ready:
 movw r30,r14
 ldd r18,Z+44
 tst r18
 brne .Lpush_emit
 ldd r0,Y+1
 std Z+14,r0
 ldd r0,Y+2
 std Z+15,r0
 ldd r0,Y+3
 std Z+16,r0
 rjmp .Lpush_advance
.Lpush_emit:
 subi r18,1
 clr r19
 movw r24,r14
 movw r22,r28
 subi r22,lo8(-(1))
 sbci r23,hi8(-(1))
 ldd r20,Y+5
 call PO_NativeDirectCommands_Emit
 tst r24
 brne 1f
 rjmp .Lpush_return
1:
 movw r30,r14
 ldd r18,Z+44
 cpi r18,1
 brne .Lpush_advance
 ldd r18,Y+5
 std Z+47,r18
.Lpush_advance:
 movw r26,r14
 adiw r26,17
 movw r30,r16
 ldd r0,Z+4
 st X+,r0
 ldd r0,Z+5
 st X+,r0
 ldd r0,Z+9
 st X+,r0
 ldd r0,Z+6
 st X+,r0
 ldd r0,Z+7
 st X+,r0
 ldd r0,Z+10
 st X,r0
 movw r30,r14
 ldd r18,Z+44
 inc r18
 std Z+44,r18
 PAIR_OWNER_CHECK
 lds r0,po_native_prepare_open
 tst r0
 breq .Lpush_window
 lds r18,po_epoch
 ldd r0,Z+41
 cp r18,r0
 brne .Lpush_window
 ldi r24,1
 rjmp .Lpush_return
.Lpush_phase:
 ldi r18,4
 rjmp .Lpush_fail
.Lpush_format:
 ldi r18,1
 rjmp .Lpush_fail
.Lpush_cache:
 ldi r18,5
 rjmp .Lpush_fail
.Lpush_window:
 ldi r18,3
.Lpush_fail:
 movw r30,r14
 std Z+42,r18
 std Z+43,r1
 clr r24
.Lpush_return:
 pop r0
 pop r0
 pop r0
 pop r0
 pop r0
 pop r29
 pop r28
 pop r17
 pop r16
 pop r15
 pop r14
 ret
.size PO_NativeDirectCommands_Push,.-PO_NativeDirectCommands_Push
