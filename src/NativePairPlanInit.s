/* Exact checked paired Init; original derived C is retained as oracle.
 * Plan13/commands50/pair42/records16/foreground6; caller buffers do not alias.
 * Private frame30 holds only the descriptor; final plan is written after every
 * check passes. Register-held values preserve C pre-IO capture semantics.
 */
#include <avr/io.h>
.macro pi_need condition,target
 \condition .Lpi_ok_\@
 rjmp \target
.Lpi_ok_\@:
.endm
.macro pi_local low,high,offset
 movw \low,r28
 subi \low,lo8(-(\offset))
 sbci \high,hi8(-(\offset))
.endm
.macro pi_triple source,offset,raw
 movw r26,\source
 adiw r26,\offset
 pi_local r30,r31,(\raw+1)
 rcall .Lpi_triple
.endm
.section .text.PO_NativePairPlanInit,"ax",@progbits
.global PO_NativeFightPlan_Init
.type PO_NativeFightPlan_Init,@function
PO_NativeFightPlan_Init:
 .irp reg,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 sbiw r28,30
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 movw r2,r24
 movw r4,r22
 movw r6,r20
 mov r17,r18
 mov r0,r2
 or r0,r3
 pi_need brne,.Lpi_zero
 mov r0,r4
 or r0,r5
 pi_need brne,.Lpi_zero
 movw r30,r4
 ld r8,Z
 ldd r9,Z+1
 mov r0,r8
 or r0,r9
 pi_need brne,.Lpi_zero
 movw r30,r8
 ld r10,Z
 ldd r11,Z+1
 mov r0,r10
 or r0,r11
 pi_need brne,.Lpi_zero
 ldd r12,Z+2
 ldd r13,Z+3
 mov r0,r12
 or r0,r13
 pi_need brne,.Lpi_zero
 movw r30,r4
 ldd r14,Z+2
 ldd r15,Z+3
 mov r0,r14
 or r0,r15
 pi_need brne,.Lpi_zero
 mov r0,r6
 or r0,r7
 pi_need brne,.Lpi_zero
 cpi r17,2
 pi_need brlo,.Lpi_zero
 lds r18,po_native_source_front
 cpi r18,2
 pi_need brlo,.Lpi_zero
 lds r18,po_native_source_front
 ldi r19,1
 eor r18,r19
 cp r17,r18
 pi_need breq,.Lpi_zero
 ldd r16,Z+46
 cpi r16,10
 pi_need brsh,.Lpi_zero
 cpi r16,251
 pi_need brlo,.Lpi_zero
 mov r18,r16
.Lpi_capacity_mod:
 subi r18,10
 brcc .Lpi_capacity_mod
 subi r18,lo8(-10)
 pi_need breq,.Lpi_zero
 ldd r18,Z+42
 tst r18
 pi_need breq,.Lpi_zero
 ldd r18,Z+43
 tst r18
 breq .Lpi_ready
 subi r18,2
 cpi r18,2
 pi_need brlo,.Lpi_zero
.Lpi_ready:
 movw r24,r6
 call PO_NativeForegroundRows_Ready
 tst r24
 pi_need brne,.Lpi_zero
 /* Exact 11 pairwise aliases: to vs five spans, to vs foreground,
  * then foreground vs the same five spans. No wrapped endpoint addition. */
 movw r22,r2
 ldi r20,13
 clr r21
 rcall .Lpi_spans
 movw r26,r6
 ldi r18,6
 clr r19
 rcall .Lpi_alias
 pi_need brcc,.Lpi_zero
 movw r22,r6
 ldi r20,6
 rcall .Lpi_spans
 movw r30,r4
 tst r17
 breq .Lpi_front_command
 adiw r30,2
.Lpi_front_command:
 ldd r12,Z+4
 ldd r13,Z+5
 lds r18,po_epoch
 mov r14,r18
 mov r18,r16
.Lpi_limit_mod:
 subi r18,9
 brcc .Lpi_limit_mod
 subi r18,lo8(-9)
 mov r15,r16
 sub r15,r18
 rcall .Lpi_active
 tst r18
 pi_need brne,.Lpi_zero
 ldi r22,lo8(31232)
 ldi r23,hi8(31232)
 clr r24
 clr r25
 pi_local r20,r21,1
 ldi r18,30
 call PO_NativeSourceCache_Read
 rcall .Lpi_active
 tst r18
 pi_need brne,.Lpi_zero
 tst r24
 pi_need brne,.Lpi_zero
 ldd r18,Y+1
 cpi r18,0x53
 pi_need breq,.Lpi_zero
 ldd r18,Y+2
 cpi r18,0x43
 pi_need breq,.Lpi_zero
 ldd r18,Y+3
 cpi r18,0x35
 pi_need breq,.Lpi_zero
 ldd r18,Y+4
 cpi r18,0x37
 pi_need breq,.Lpi_zero
 movw r30,r10
 ldd r18,Z+13
 ldd r19,Y+5
 cp r18,r19
 pi_need breq,.Lpi_zero
 ldd r18,Y+6
 cpi r18,144
 pi_need breq,.Lpi_zero
 ldd r18,Y+7
 cpi r18,10
 pi_need breq,.Lpi_zero
 ldd r18,Y+8
 tst r18
 pi_need breq,.Lpi_zero
 ldd r18,Z+10
 ldd r19,Y+27
 cp r18,r19
 pi_need breq,.Lpi_zero
 ldd r18,Z+11
 ldd r19,Y+28
 cp r18,r19
 pi_need breq,.Lpi_zero
 ldd r18,Y+29
 cpi r18,2
 pi_need brlo,.Lpi_zero
 ldd r18,Y+30
 tst r18
 pi_need breq,.Lpi_zero
 /* A raw triple compares to the FULL initialized u32, including high=0. */
 pi_triple r8,20,8
 pi_triple r8,28,11
 pi_triple r8,12,14
 movw r26,r4
 adiw r26,4
 pi_local r30,r31,18
 rcall .Lpi_command
 movw r26,r4
 adiw r26,6
 pi_local r30,r31,21
 rcall .Lpi_command
 pi_triple r6,0,23
 movw r30,r6
 ldd r18,Z+4
 cp r18,r14
 pi_need breq,.Lpi_zero
 rcall .Lpi_active
 tst r18
 pi_need brne,.Lpi_zero
 movw r30,r2
 st Z+,r4
 st Z+,r5
 st Z+,r6
 st Z+,r7
 st Z+,r12
 st Z+,r13
 st Z+,r14
 .rept 4
 st Z+,r1
 .endr
 st Z+,r15
 st Z,r17
 ldi r24,1
 rjmp .Lpi_return
.Lpi_zero:
 clr r24
.Lpi_return:
 /* Fixed Y also safely unwinds private validation helpers on failure. */
 adiw r28,30
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 .irp reg,29,28,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
/* A22:23, N20:21, B26:27, M18:19. Carry iff alias. A/N remain. */
.Lpi_alias:
 cp r26,r22
 cpc r27,r23
 brlo .Lpi_alias_below
 movw r30,r26
 sub r30,r22
 sbc r31,r23
 cp r30,r20
 cpc r31,r21
 ret
.Lpi_alias_below:
 movw r30,r22
 sub r30,r26
 sbc r31,r27
 cp r30,r18
 cpc r31,r19
 ret
.Lpi_spans:
 movw r26,r4
 ldi r18,50
 clr r19
 rcall .Lpi_checkspan
 movw r26,r8
 ldi r18,42
 clr r19
 rcall .Lpi_checkspan
 movw r26,r10
 ldi r18,16
 clr r19
 rcall .Lpi_checkspan
 movw r26,r12
 ldi r18,192
 ldi r19,1
 rcall .Lpi_checkspan
 movw r26,r14
 mov r18,r16
 clr r19
.Lpi_checkspan:
 rcall .Lpi_alias
 pi_need brcc,.Lpi_zero
 ret
.Lpi_triple:
 ldi r20,3
.Lpi_triple_byte:
 ld r18,X+
 ld r19,Z+
 cp r18,r19
 pi_need breq,.Lpi_zero
 dec r20
 brne .Lpi_triple_byte
 ld r18,X
 tst r18
 pi_need breq,.Lpi_zero
 ret
.Lpi_command:
 ldi r20,2
.Lpi_command_byte:
 ld r18,X+
 ld r19,Z+
 cp r18,r19
 pi_need breq,.Lpi_zero
 dec r20
 brne .Lpi_command_byte
 ld r18,Z
 cpi r18,1
 pi_need breq,.Lpi_zero
 ret
.Lpi_active:
 lds r18,po_native_prepare_open
 tst r18
 breq .Lpi_inactive
 lds r18,po_epoch
 cp r18,r14
 brne .Lpi_inactive
 ldi r18,1
 ret
.Lpi_inactive:
 clr r18
 ret
.size PO_NativeFightPlan_Init,.-PO_NativeFightPlan_Init
