/* NR54 grouped payload and atomic raw record expansion.
 * Payload ABI state24/address22/bytes20/mask18/wanted16/programs14.
 * Expand ABI state24/raw22/bytes20/program18. Caller inputs are disjoint.
 * Expansion validates every operand before writing any destination byte.
 * Payload retains the original scalar path for bounded sizes105..255.
 */
#include <avr/io.h>
.macro ng_need condition,target
 \condition .Lng_ok_\@
 rjmp \target
.Lng_ok_\@:
.endm

.section .text.PO_NativeIndependent_GroupExpand,"ax",@progbits
.global PO_NativeIndependent_GroupExpand
.type PO_NativeIndependent_GroupExpand,@function
PO_NativeIndependent_GroupExpand:
 push r28
 push r29
 movw r28,r24
 movw r30,r22
 movw r26,r18
 movw r24,r30
 tst r20
 ng_need brne,.Lexpand_format
 cpi r20,13
 ng_need brlo,.Lexpand_format
 ld r22,Z+
 mov r18,r22
 andi r18,192
 ng_need breq,.Lexpand_format
 mov r18,r22
 andi r18,6
 cpi r18,4
 ng_need brne,.Lexpand_format
 sbrs r22,3
 rjmp .Lexpand_spi_flags
 mov r18,r22
 andi r18,3
 cpi r18,3
 ng_need breq,.Lexpand_format
.Lexpand_spi_flags:
 mov r18,r22
 andi r18,48
 breq .Lexpand_needed
 sbrs r22,0
 rjmp .Lexpand_format
.Lexpand_needed:
 ldi r23,1
 sbrc r22,0
 subi r23,lo8(-3)
 sbrc r22,5
 subi r23,lo8(-2)
 sbrc r22,1
 subi r23,lo8(-3)
 sbrc r22,2
 subi r23,lo8(-3)
 cp r20,r23
 ng_need breq,.Lexpand_format
 sbrs r22,0
 rjmp .Lexpand_check_a
 ld r18,Z+
 ld r19,Z+
 cpi r19,128
 ng_need brlo,.Lexpand_format
 adiw r30,1
 sbrs r22,5
 rjmp .Lexpand_check_a
 ld r18,Z+
 ld r19,Z+
 cpi r19,128
 ng_need brlo,.Lexpand_format
.Lexpand_check_a:
 sbrs r22,1
 rjmp .Lexpand_check_b
 ld r18,Z+
 ld r19,Z+
 mov r0,r18
 or r0,r19
 ng_need brne,.Lexpand_format
 cpi r19,64
 ng_need brlo,.Lexpand_format
 adiw r30,1
.Lexpand_check_b:
 sbrs r22,2
 rjmp .Lexpand_commit
 ld r18,Z+
 ld r19,Z+
 mov r0,r18
 or r0,r19
 ng_need brne,.Lexpand_format
 cpi r19,128
 ng_need brlo,.Lexpand_format
.Lexpand_commit:
 movw r30,r26
 .rept 16
 st Z+,r1
 .endr
 sbiw r30,16
 movw r26,r24
 adiw r26,1
 mov r18,r22
 andi r18,31
 std Z+15,r18
 sbrs r22,0
 rjmp .Lexpand_store_a
 ld r18,X+
 ld r19,X+
 st Z,r18
 std Z+1,r19
 std Z+4,r18
 std Z+5,r19
 ld r18,X+
 std Z+14,r18
 sbrs r22,5
 rjmp .Lexpand_store_a
 ld r18,X+
 ld r19,X+
 std Z+4,r18
 std Z+5,r19
.Lexpand_store_a:
 sbrs r22,1
 rjmp .Lexpand_store_b
 ld r18,X+
 ld r19,X+
 std Z+8,r18
 std Z+9,r19
 ld r18,X+
 std Z+12,r18
.Lexpand_store_b:
 sbrs r22,2
 rjmp .Lexpand_good
 ld r18,X+
 ld r19,X+
 std Z+10,r18
 std Z+11,r19
 ld r18,X
 std Z+13,r18
.Lexpand_good:
 ldi r24,1
 rjmp .Lexpand_return
.Lexpand_format:
 ldi r18,1
 std Y+27,r18
 clr r24
.Lexpand_return:
 pop r29
 pop r28
 ret
.size PO_NativeIndependent_GroupExpand,.-PO_NativeIndependent_GroupExpand

.section .text.PO_NativeIndependent_GroupPayload,"ax",@progbits
.global PO_NativeIndependent_GroupPayload
.type PO_NativeIndependent_GroupPayload,@function
PO_NativeIndependent_GroupPayload:
 .irp reg,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,28,29
 push r\reg
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 subi r28,lo8(104)
 sbci r29,hi8(104)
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
 movw r12,r14
 tst r7
 ng_need brne,.Lpayload_format
 tst r6
 ng_need brne,.Lpayload_format
 movw r30,r2
 ldd r18,Z+12
 ldd r19,Z+13
 cp r4,r18
 cpc r5,r19
 ng_need brlo,.Lpayload_format
 sub r18,r4
 sbc r19,r5
 cp r18,r6
 cpc r19,r1
 ng_need brsh,.Lpayload_format
 /* Same8-bit popcount identity as the portable grouped specification. */
 mov r18,r7
 mov r19,r18
 lsr r19
 andi r19,85
 sub r18,r19
 mov r19,r18
 andi r18,51
 lsr r19
 lsr r19
 andi r19,51
 add r18,r19
 mov r19,r18
 swap r19
 andi r19,15
 add r18,r19
 andi r18,15
 mov r9,r18
 mov r18,r6
 cpi r18,105
 brlo .Lpayload_bulk
 rjmp .Lpayload_scalar
.Lpayload_bulk:
 cp r9,r6
 ng_need brlo,.Lpayload_format
 movw r24,r2
 movw r22,r4
 movw r20,r28
 subi r20,lo8(-1)
 sbci r21,hi8(-1)
 mov r18,r6
 call PO_NativeIndependent_Read
 tst r24
 ng_need brne,.Lpayload_bad
 ldd r18,Y+1
 cp r18,r9
 ng_need breq,.Lpayload_format
 movw r26,r28
 adiw r26,1
 mov r19,r9
 clr r20
.Lpayload_offsets:
 ld r18,X+
 cp r18,r9
 ng_need brsh,.Lpayload_format
 cp r18,r6
 ng_need brlo,.Lpayload_format
 cp r20,r18
 ng_need brlo,.Lpayload_format
 mov r20,r18
 dec r19
 brne .Lpayload_offsets
 clr r11
 ldi r18,8
 mov r10,r18
.Lpayload_bulk_fine:
 sbrs r7,0
 rjmp .Lpayload_bulk_next
 sbrs r8,0
 rjmp .Lpayload_bulk_index
 movw r26,r28
 adiw r26,1
 add r26,r11
 adc r27,r1
 ld r18,X+
 mov r19,r6
 mov r20,r11
 inc r20
 cp r20,r9
 brsh .Lpayload_end
 ld r19,X
.Lpayload_end:
 sub r19,r18
 movw r22,r28
 subi r22,lo8(-1)
 sbci r23,hi8(-1)
 add r22,r18
 adc r23,r1
 mov r20,r19
 movw r18,r12
 movw r24,r2
 call PO_NativeIndependent_GroupExpand
 tst r24
 ng_need brne,.Lpayload_bad
.Lpayload_bulk_index:
 inc r11
.Lpayload_bulk_next:
 lsr r7
 lsr r8
 ldi r18,16
 add r12,r18
 adc r13,r1
 dec r10
 brne .Lpayload_bulk_fine
 rjmp .Lpayload_good
.Lpayload_scalar:
 clr r11
 ldi r18,8
 mov r10,r18
.Lpayload_scalar_fine:
 sbrs r7,0
 rjmp .Lpayload_scalar_next
 sbrs r8,0
 rjmp .Lpayload_scalar_index
 movw r24,r2
 movw r22,r4
 mov r20,r6
 mov r18,r9
 mov r16,r11
 movw r14,r12
 call PO_NativeIndependent_Decode
 tst r24
 ng_need brne,.Lpayload_bad
.Lpayload_scalar_index:
 inc r11
.Lpayload_scalar_next:
 lsr r7
 lsr r8
 ldi r18,16
 add r12,r18
 adc r13,r1
 dec r10
 brne .Lpayload_scalar_fine
.Lpayload_good:
 ldi r24,1
 rjmp .Lpayload_return
.Lpayload_format:
 movw r30,r2
 ldi r18,1
 std Z+27,r18
.Lpayload_bad:
 clr r24
.Lpayload_return:
 subi r28,lo8(-104)
 sbci r29,hi8(-104)
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 .irp reg,29,28,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
.size PO_NativeIndependent_GroupPayload,.-PO_NativeIndependent_GroupPayload
