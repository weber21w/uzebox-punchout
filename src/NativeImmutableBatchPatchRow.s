/* IF01 adjacent-row temporal emitter. ABI reuse24,commands22,Y20,row18.
 * C reference: NativeImmutableBatchPatch.c. Existing checked SPI/flush and
 * window helpers remain shared. No new state: pending/last in reserved0/1,
 * previous actors in previous6, complete records in the existing <=90B batch.
 */
#include <avr/io.h>
.macro bp_need condition,target
 \condition .Lbp_ok_\@
 rjmp \target
.Lbp_ok_\@:
.endm
.section .text.PO_NativeImmutableBatchPatch_Row,"ax",@progbits
.global PO_NativeImmutableBatchPatch_Row
.type PO_NativeImmutableBatchPatch_Row,@function
PO_NativeImmutableBatchPatch_Row:
 mov r0,r24
 or r0,r25
 breq .Lbp_leaf_bad
 mov r0,r22
 or r0,r23
 breq .Lbp_leaf_bad
 mov r0,r18
 or r0,r19
 brne 1f
.Lbp_leaf_bad:
 ldi r24,0
 ret
1:
 .irp reg,2,3,4,5,6,7,8,9,16,17,28,29
 push r\reg
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 sbiw r28,7
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 movw r2,r24
 movw r4,r22
 movw r6,r18
 mov r24,r20
 subi r24,80
 mov r8,r24
 movw r30,r2
 ldd r18,Z+10
 tst r18
 bp_need breq,.Lbp_phase
 ldd r18,Z+11
 cpi r18,2
 bp_need breq,.Lbp_phase
 movw r30,r4
 ldd r18,Z+42
 tst r18
 bp_need breq,.Lbp_phase
 ldd r18,Z+43
 cpi r18,1
 bp_need breq,.Lbp_phase
 ld r18,Z
 ldd r19,Z+1
 movw r26,r2
 ld r24,X+
 ld r25,X
 mov r0,r24
 or r0,r25
 bp_need brne,.Lbp_format
 cp r18,r24
 cpc r19,r25
 bp_need breq,.Lbp_format
 ldd r18,Z+2
 ldd r19,Z+3
 or r18,r19
 bp_need brne,.Lbp_format
 ldi r24,144
 cp r8,r24
 bp_need brlo,.Lbp_format
 movw r30,r6
 ldd r18,Z+4
 ldd r19,Z+5
 mov r0,r18
 or r0,r19
 bp_need brne,.Lbp_format
 cpi r19,64
 bp_need brlo,.Lbp_format
 ldd r18,Z+6
 ldd r19,Z+7
 mov r0,r18
 or r0,r19
 bp_need brne,.Lbp_format
 cpi r19,128
 bp_need brlo,.Lbp_format
 ldd r18,Z+8
 subi r18,16
 cpi r18,128
 bp_need brlo,.Lbp_format
 mov r24,r8
 rcall .Lbp_mask
 tst r24
 bp_need brne,.Lbp_format
 movw r30,r4
 ldd r18,Z+46
 cpi r18,10
 bp_need brsh,.Lbp_format
 cpi r18,91
 bp_need brlo,.Lbp_format
 ldd r9,Z+25
 ldi r24,2
 cp r9,r24
 bp_need brlo,.Lbp_format
 ldd r19,Z+45
 tst r9
 brne .Lbp_pending_check
 tst r19
 bp_need breq,.Lbp_format
 rjmp .Lbp_checked
.Lbp_pending_check:
 ldd r24,Z+26
 cpi r24,143
 bp_need brlo,.Lbp_format
 inc r24
 cp r8,r24
 bp_need breq,.Lbp_format
 subi r18,10
 cp r18,r19
 bp_need brsh,.Lbp_format
.Lbp_checked:
 movw r24,r2
 movw r22,r4
 call PO_NativeImmutableBatchPatch_Window
 tst r24
 bp_need brne,.Lbp_return
 movw r30,r2
 ld r24,Z
 ldd r25,Z+1
 movw r30,r6
 ld r20,Z
 ldd r21,Z+1
 ldd r22,Z+2
 ldd r23,Z+3
 movw r18,r28
 subi r18,lo8(-1)
 sbci r19,hi8(-1)
 call PO_NativeImmutableSources_Address
 tst r24
 bp_need brne,.Lbp_format
 ldd r18,Y+1
 std Y+5,r18
 ldd r18,Y+2
 std Y+6,r18
 ldd r18,Y+3
 lsr r18
 ldi r18,0
 ror r18
 movw r30,r6
 ldd r19,Z+8
 subi r19,16
 or r18,r19
 std Y+7,r18
 tst r9
 breq .Lbp_first
 movw r24,r4
 movw r22,r28
 subi r22,lo8(-5)
 sbci r23,hi8(-5)
 ldi r20,21
 mov r18,r8
 dec r18
 clr r19
 call PO_NativeImmutableCommands_Emit
 tst r24
 bp_need brne,.Lbp_command_error
 rjmp .Lbp_actors
.Lbp_first:
 mov r24,r8
 tst r24
 breq 1f
 dec r24
 rjmp 2f
1:
 ldi r24,151
2:
 ldi r18,10
 mul r24,r18
 movw r20,r0
 clr r1
 movw r18,r28
 subi r18,lo8(-5)
 sbci r19,hi8(-5)
 ldi r16,3
 movw r24,r2
 movw r22,r4
 call PO_NativeImmutableBatchPatch_Write
 tst r24
 bp_need brne,.Lbp_return
.Lbp_actors:
 movw r30,r6
 movw r26,r4
 adiw r26,17
 ldd r18,Z+4
 st X+,r18
 ldd r18,Z+5
 st X+,r18
 ldd r18,Z+9
 st X+,r18
 ldd r18,Z+6
 st X+,r18
 ldd r18,Z+7
 st X+,r18
 ldd r18,Z+10
 st X,r18
 movw r30,r4
 std Z+26,r8
 ldi r24,143
 cp r8,r24
 brsh .Lbp_last
 mov r24,r8
 inc r24
 rcall .Lbp_mask
 tst r24
 breq .Lbp_last
 movw r30,r4
 ldi r24,1
 std Z+25,r24
 rjmp .Lbp_final_window
.Lbp_last:
 movw r30,r4
 ldd r18,Z+45
 tst r18
 breq .Lbp_write_last
 movw r24,r4
 mov r22,r8
 dec r22
 clr r23
 call PO_NativeImmutableCommands_Flush
 tst r24
 bp_need brne,.Lbp_command_error
.Lbp_write_last:
 ldi r24,10
 mul r8,r24
 movw r20,r0
 clr r1
 subi r20,lo8(-3)
 sbci r21,hi8(-3)
 movw r18,r4
 subi r18,lo8(-17)
 sbci r19,hi8(-17)
 ldi r16,6
 movw r24,r2
 movw r22,r4
 call PO_NativeImmutableBatchPatch_Write
 tst r24
 bp_need brne,.Lbp_return
 movw r30,r4
 std Z+25,r1
.Lbp_final_window:
 movw r24,r2
 movw r22,r4
 call PO_NativeImmutableBatchPatch_Window
 rjmp .Lbp_return
.Lbp_command_error:
 movw r30,r4
 ldd r20,Z+42
 tst r20
 brne .Lbp_fail
 ldi r20,3
 rjmp .Lbp_fail
.Lbp_phase:
 ldi r20,4
 rjmp .Lbp_fail
.Lbp_format:
 ldi r20,1
.Lbp_fail:
 movw r24,r2
 movw r22,r4
 call PO_NativeImmutableBatchPatch_Fail
.Lbp_return:
 adiw r28,7
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 .irp reg,29,28,17,16,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
.Lbp_mask:
 mov r18,r24
 andi r18,7
 lsr r24
 lsr r24
 lsr r24
 movw r26,r2
 adiw r26,16
 add r26,r24
 adc r27,r1
 ld r24,X
 ldi r19,1
1:
 tst r18
 breq 2f
 lsl r19
 dec r18
 rjmp 1b
2:
 and r24,r19
 ret
.size PO_NativeImmutableBatchPatch_Row,.-PO_NativeImmutableBatchPatch_Row
