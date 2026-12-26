/* NR54 selected-row decoder. Complete offset-table checks, one bounded row
 * read, atomic16-byte program. No predictor history or inactive-row decode.
 * Original C specification is NativeIndependentReference.c. Private frame36.
 */
#include <avr/io.h>
.macro ni_need condition,target
 \condition .Lni_ok_\@
 rjmp \target
.Lni_ok_\@:
.endm
.macro ni_local low,high,offset
 movw \low,r28
 subi \low,lo8(-(\offset))
 sbci \high,hi8(-(\offset))
.endm
.section .text.PO_NativeIndependent_Decode,"ax",@progbits
.global PO_NativeIndependent_Decode
.type PO_NativeIndependent_Decode,@function
PO_NativeIndependent_Decode:
 mov r0,r24
 or r0,r25
 ni_need brne,.Lni_leaf_zero
 mov r0,r14
 or r0,r15
 ni_need brne,.Lni_leaf_zero
 tst r20
 ni_need brne,.Lni_leaf_zero
 tst r18
 ni_need brne,.Lni_leaf_zero
 cpi r18,9
 ni_need brlo,.Lni_leaf_zero
 cp r16,r18
 ni_need brlo,.Lni_leaf_zero
 .irp reg,2,3,4,5,6,7,8,9,10,11,12,13,28,29
 push r\reg
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 sbiw r28,36
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 movw r2,r24
 movw r4,r22
 mov r6,r20
 mov r7,r18
 mov r8,r16
 movw r10,r14
 cp r7,r6
 ni_need brlo,.Lni_format
 movw r30,r2
 ldd r18,Z+12
 ldd r19,Z+13
 cp r4,r18
 cpc r5,r19
 ni_need brlo,.Lni_format
 sub r18,r4
 sbc r19,r5
 cp r18,r6
 cpc r19,r1
 ni_need brsh,.Lni_format
 movw r24,r2
 movw r22,r4
 ni_local r20,r21,1
 mov r18,r7
 call PO_NativeIndependent_Read
 tst r24
 ni_need brne,.Lni_zero
 ldd r18,Y+1
 cp r18,r7
 ni_need breq,.Lni_format
 ni_local r26,r27,1
 mov r19,r7
 clr r20
.Lni_offsets:
 ld r18,X+
 cp r18,r7
 ni_need brsh,.Lni_format
 cp r18,r6
 ni_need brlo,.Lni_format
 cp r20,r18
 ni_need brlo,.Lni_format
 mov r20,r18
 dec r19
 brne .Lni_offsets
 ni_local r26,r27,1
 add r26,r8
 adc r27,r1
 ld r19,X+
 mov r18,r8
 inc r18
 cp r18,r7
 brlo .Lni_next_offset
 mov r18,r6
 rjmp .Lni_size
.Lni_next_offset:
 ld r18,X
.Lni_size:
 sub r18,r19
 cpi r18,13
 ni_need brlo,.Lni_format
 mov r9,r18
 movw r22,r4
 add r22,r19
 adc r23,r1
 movw r24,r2
 ni_local r20,r21,9
 call PO_NativeIndependent_Read
 tst r24
 ni_need brne,.Lni_zero
 ldd r12,Y+9
 mov r18,r12
 andi r18,192
 ni_need breq,.Lni_format
 mov r18,r12
 andi r18,6
 cpi r18,4
 ni_need brne,.Lni_format
 sbrs r12,3
 rjmp .Lni_check_spi
 mov r18,r12
 andi r18,3
 cpi r18,3
 ni_need breq,.Lni_format
.Lni_check_spi:
 mov r18,r12
 andi r18,48
 breq .Lni_needed
 sbrs r12,0
 rjmp .Lni_format
.Lni_needed:
 ldi r19,1
 sbrc r12,0
 subi r19,lo8(-3)
 sbrc r12,5
 subi r19,lo8(-2)
 sbrc r12,1
 subi r19,lo8(-3)
 sbrc r12,2
 subi r19,lo8(-3)
 cp r9,r19
 ni_need breq,.Lni_format
 ni_local r26,r27,21
 ldi r18,16
.Lni_clear:
 st X+,r1
 dec r18
 brne .Lni_clear
 mov r18,r12
 andi r18,31
 std Y+36,r18
 ni_local r30,r31,10
 sbrs r12,0
 rjmp .Lni_a
 ld r18,Z+
 ld r19,Z+
 cpi r19,128
 ni_need brlo,.Lni_format
 std Y+21,r18
 std Y+22,r19
 std Y+25,r18
 std Y+26,r19
 ld r18,Z+
 std Y+35,r18
 sbrs r12,5
 rjmp .Lni_a
 ld r18,Z+
 ld r19,Z+
 cpi r19,128
 ni_need brlo,.Lni_format
 std Y+25,r18
 std Y+26,r19
.Lni_a:
 sbrs r12,1
 rjmp .Lni_b
 ld r18,Z+
 ld r19,Z+
 mov r0,r18
 or r0,r19
 ni_need brne,.Lni_format
 cpi r19,64
 ni_need brlo,.Lni_format
 std Y+29,r18
 std Y+30,r19
 ld r18,Z+
 std Y+33,r18
.Lni_b:
 sbrs r12,2
 rjmp .Lni_publish
 ld r18,Z+
 ld r19,Z+
 mov r0,r18
 or r0,r19
 ni_need brne,.Lni_format
 cpi r19,128
 ni_need brlo,.Lni_format
 std Y+31,r18
 std Y+32,r19
 ld r18,Z
 std Y+34,r18
.Lni_publish:
 ni_local r30,r31,21
 movw r26,r10
 ldi r18,16
.Lni_copy:
 ld r19,Z+
 st X+,r19
 dec r18
 brne .Lni_copy
 ldi r24,1
 rjmp .Lni_return
.Lni_format:
 movw r30,r2
 ldi r18,1
 std Z+27,r18
.Lni_zero:
 clr r24
.Lni_return:
 adiw r28,36
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 .irp reg,29,28,13,12,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
.Lni_leaf_zero:
 clr r24
 ret
.size PO_NativeIndependent_Decode,.-PO_NativeIndependent_Decode
