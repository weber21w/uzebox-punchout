/* Checked private partial-field callback, same contract as v114 C Visit.
 * ABI context24,Y22,phase20,row18. Stream31/reuse34/frame4 unchanged.
 * Phase0 is a no-frame leaf; phase1 saves three registers around the actual
 * checked batch emitter. No new SRAM, SPI helper or publication operation.
 */
.macro sv_need condition,target
 \condition .Lsv_ok_\@
 rjmp \target
.Lsv_ok_\@:
.endm
.section .text.PO_NativeImmutableReusedFight_Visit,"ax",@progbits
.global PO_NativeImmutableReusedFight_Visit
.type PO_NativeImmutableReusedFight_Visit,@function
PO_NativeImmutableReusedFight_Visit:
 mov r0,r24
 or r0,r25
 sv_need brne,.Lsv_zero
 mov r0,r18
 or r0,r19
 sv_need brne,.Lsv_zero
 movw r30,r24
 ldd r0,Z+7
 dec r0
 sv_need breq,.Lsv_zero
 ldd r0,Z+6
 tst r0
 sv_need breq,.Lsv_zero
 cpi r20,2
 sv_need brlo,.Lsv_zero
 mov r23,r20
 ldd r20,Z+28
 ldd r21,Z+29
 mov r0,r20
 or r0,r21
 sv_need brne,.Lsv_zero
 movw r30,r20
 ldd r0,Z+11
 dec r0
 dec r0
 sv_need breq,.Lsv_zero
 ldd r0,Z+15
 dec r0
 dec r0
 dec r0
 sv_need breq,.Lsv_zero
 subi r22,80
 cpi r22,144
 sv_need brlo,.Lsv_zero
 mov r0,r22
 lsr r0
 lsr r0
 lsr r0
 movw r26,r20
 adiw r26,16
 add r26,r0
 adc r27,r1
 ld r27,X
 mov r30,r22
 andi r30,7
 ldi r26,1
1:
 tst r30
 breq 2f
 lsl r26
 dec r30
 rjmp 1b
2:
 and r27,r26
 sv_need brne,.Lsv_zero
 movw r30,r24
 ldd r26,Z+5
 tst r23
 brne .Lsv_emit
 cp r22,r26
 sv_need brsh,.Lsv_zero
 ldd r26,Z+2
 ldd r27,Z+3
 movw r30,r26
 ldd r0,Z+2
 movw r30,r20
 ldd r26,Z+9
 cp r0,r26
 sv_need breq,.Lsv_zero
 movw r30,r24
 std Z+5,r22
 ldd r26,Z+2
 ldd r27,Z+3
 movw r30,r26
 ld r26,Z
 ldd r27,Z+1
 mov r30,r22
 clr r31
 lsl r30
 rol r31
 add r30,r22
 adc r31,r1
 add r26,r30
 adc r27,r31
 ld r20,X+
 ld r21,X+
 ld r22,X
 movw r30,r18
 st Z,r20
 std Z+1,r21
 std Z+2,r1
 std Z+3,r1
 std Z+8,r22
 ldi r24,1
 ret
.Lsv_emit:
 cp r22,r26
 sv_need breq,.Lsv_failed_row
 push r2
 push r3
 push r4
 movw r2,r24
 mov r4,r22
 ld r26,Z
 ldd r27,Z+1
 movw r24,r20
 movw r22,r26
 mov r20,r4
 subi r20,-80
 call PO_NativeImmutableBatchPatch_Row
 tst r24
 breq .Lsv_failed_emit
 movw r30,r2
 mov r18,r4
 inc r18
 std Z+5,r18
 ldd r18,Z+30
 inc r18
 std Z+30,r18
 ldi r24,1
 rjmp .Lsv_restore
.Lsv_failed_emit:
 movw r30,r2
 ldi r18,3
 std Z+6,r18
 std Z+7,r1
 clr r24
.Lsv_restore:
 pop r4
 pop r3
 pop r2
 ret
.Lsv_zero:
 ldi r24,0
 ret
.Lsv_failed_row:
 movw r30,r24
 ldi r20,3
 std Z+6,r20
 std Z+7,r1
 ldi r24,0
 ret
.size PO_NativeImmutableReusedFight_Visit,.-PO_NativeImmutableReusedFight_Visit
