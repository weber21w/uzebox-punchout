/* Private IF01 foreground patch. Exact C reference: NativeForegroundRowsPatch.c.
 * ABI index24,source22,work20,capacity18,frame16,catalog14,mask12.
 * Work0..291 only; mapper348..447 and unmasked foreground rows survive.
 * Eighteen saved registers and an eight-byte source copy, no static SRAM.
 */
#include <avr/io.h>
.macro fp_need condition,target
 \condition .Lfp_ok_\@
 rjmp \target
.Lfp_ok_\@:
.endm
.section .text.PO_NativeForegroundSRAM_Patch,"ax",@progbits
.global PO_NativeForegroundSRAM_Patch
.type PO_NativeForegroundSRAM_Patch,@function
PO_NativeForegroundSRAM_Patch:
 mov r0,r16
 or r0,r17
 brne 1f
 ldi r24,0
 ret
1:
 movw r30,r16
 std Z+3,r1
 .irp reg,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 sbiw r28,8
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 movw r2,r24
 movw r4,r22
 movw r6,r20
 movw r8,r16
 movw r10,r14
 mov r0,r2
 or r0,r3
 fp_need brne,.Lfp_bad
 mov r0,r4
 or r0,r5
 fp_need brne,.Lfp_bad
 mov r0,r6
 or r0,r7
 fp_need brne,.Lfp_bad
 mov r0,r10
 or r0,r11
 fp_need brne,.Lfp_bad
 mov r0,r12
 or r0,r13
 fp_need brne,.Lfp_bad
 cpi r18,lo8(432)
 ldi r24,hi8(432)
 cpc r19,r24
 fp_need brsh,.Lfp_bad
 movw r30,r8
 ld r24,Z
 ldd r25,Z+1
 or r24,r25
 fp_need brne,.Lfp_bad
 movw r30,r4
 ld r24,Z
 ldd r25,Z+1
 or r24,r25
 fp_need brne,.Lfp_bad
 ldd r24,Z+3
 cpi r24,8
 breq 1f
 cpi r24,16
 fp_need breq,.Lfp_bad
1:
 ldd r24,Z+4
 cpi r24,32
 fp_need brlo,.Lfp_bad
 ldd r24,Z+5
 cpi r24,4
 fp_need brlo,.Lfp_bad
 ldd r18,Z+6
 movw r30,r2
 ldd r24,Z+12
 ldd r25,Z+13
 or r24,r25
 fp_need brne,.Lfp_bad
 ldd r24,Z+14
 ldd r25,Z+15
 or r24,r25
 fp_need brne,.Lfp_bad
 ldd r24,Z+19
 cp r24,r18
 fp_need breq,.Lfp_bad
 movw r26,r10
 adiw r26,22
 ld r25,X
 cp r24,r25
 fp_need breq,.Lfp_bad
 adiw r26,3
 ld r24,X
 cpi r24,1
 fp_need breq,.Lfp_bad
 movw r26,r10
 ld r18,X+
 ld r19,X+
 ldd r24,Z+12
 ldd r25,Z+13
 cp r18,r24
 cpc r19,r25
 fp_need breq,.Lfp_bad
 ld r18,X+
 ld r19,X
 ldd r24,Z+16
 ldd r25,Z+17
 cp r18,r24
 cpc r19,r25
 fp_need breq,.Lfp_bad
 ldd r24,Z+21
 tst r24
 breq 1f
 cpi r24,3
 fp_need breq,.Lfp_bad
1:
 std Z+21,r1
 lds r17,po_epoch
 movw r30,r8
 std Z+2,r17
 lds r24,po_native_prepare_open
 tst r24
 fp_need brne,.Lfp_bad
 movw r24,r4
 movw r22,r6
 call PO_NativeForeground_Events
 tst r24
 fp_need brne,.Lfp_bad
 movw r26,r4
 movw r30,r28
 adiw r30,1
 .rept 8
 ld r0,X+
 st Z+,r0
 .endr
 movw r10,r6
 ldi r24,lo8(268)
 add r10,r24
 ldi r24,hi8(268)
 adc r11,r24
 ldi r24,80
 mov r14,r24
.Lfp_next:
 ldi r24,224
 cp r14,r24
 brlo 1f
 rjmp .Lfp_finished
1:
 mov r24,r14
 movw r22,r12
 rcall .Lfp_bit
 tst r24
 brne .Lfp_span
 inc r14
 rjmp .Lfp_next
.Lfp_span:
 mov r15,r14
 inc r15
.Lfp_end:
 ldi r24,224
 cp r15,r24
 brsh .Lfp_group
 mov r24,r15
 movw r22,r12
 rcall .Lfp_bit
 tst r24
 breq .Lfp_group
 mov r24,r15
 movw r22,r6
 rcall .Lfp_bit
 tst r24
 brne .Lfp_group
 inc r15
 rjmp .Lfp_end
.Lfp_group:
 rcall .Lfp_admitted
 tst r24
 fp_need brne,.Lfp_interrupted
 std Y+3,r14
 movw r24,r28
 adiw r24,1
 movw r22,r6
 subi r22,lo8(-18)
 sbci r23,hi8(-18)
 ldi r20,249
 clr r21
 call PO_NativeForeground_Key
 cpi r24,255
 brne 1f
 cpi r25,255
 fp_need brne,.Lfp_bad
1:
 mov r18,r24
 or r18,r25
 breq .Lfp_empty
 mov r18,r15
 sub r18,r14
 cpi r18,9
 fp_need brlo,.Lfp_format
 movw r20,r24
 movw r24,r2
 movw r22,r6
 subi r22,lo8(-18)
 sbci r23,hi8(-18)
 movw r18,r10
 call PO_NativeForegroundVector_Find
 mov r16,r24
 tst r24
 fp_need brne,.Lfp_bad
 rjmp .Lfp_copy
.Lfp_empty:
 ldi r16,255
 movw r30,r2
 ldd r18,Z+16
 ldd r19,Z+17
 movw r26,r10
 ldi r20,8
 ldi r21,88
1:
 st X+,r18
 st X+,r19
 st X+,r21
 dec r20
 brne 1b
.Lfp_copy:
 mov r24,r14
 andi r24,7
 ldi r30,lo8(.Lfp_bits)
 ldi r31,hi8(.Lfp_bits)
 add r30,r24
 adc r31,r1
 lpm r18,Z
 and r18,r16
 fp_need brne,.Lfp_bad
 mov r18,r24
 lsl r24
 add r24,r18
 movw r30,r10
 add r30,r24
 adc r31,r1
 ld r24,Z+
 ld r25,Z+
 ld r18,Z
 movw r30,r2
 ldd r20,Z+12
 ldd r21,Z+13
 cp r24,r20
 cpc r25,r21
 fp_need brlo,.Lfp_format
 subi r18,16
 cpi r18,128
 fp_need brlo,.Lfp_format
 subi r18,-16
 mov r20,r14
 subi r20,80
 clr r21
 movw r22,r20
 lsl r20
 rol r21
 add r20,r22
 adc r21,r1
 movw r30,r8
 ld r26,Z
 ldd r27,Z+1
 add r26,r20
 adc r27,r21
 st X+,r24
 st X+,r25
 st X,r18
 inc r14
 cp r14,r15
 brlo .Lfp_copy
 rjmp .Lfp_next
.Lfp_finished:
 rcall .Lfp_admitted
 tst r24
 brne .Lfp_return
.Lfp_interrupted:
 ldi r18,3
 rjmp .Lfp_fail
.Lfp_format:
 ldi r18,1
.Lfp_fail:
 movw r30,r2
 std Z+21,r18
.Lfp_bad:
 ldi r24,0
.Lfp_return:
 adiw r28,8
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 .irp reg,29,28,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
/* Private leaf helpers, all anchors and r14..17 retained. */
.Lfp_admitted:
 lds r24,po_native_prepare_open
 tst r24
 breq 1f
 lds r24,po_epoch
 cp r24,r17
 brne 1f
 ldi r24,1
 ret
1:
 clr r24
 ret
.Lfp_bit:
 subi r24,80
 mov r18,r24
 andi r18,7
 ldi r30,lo8(.Lfp_bits)
 ldi r31,hi8(.Lfp_bits)
 add r30,r18
 adc r31,r1
 lpm r19,Z
 lsr r24
 lsr r24
 lsr r24
 movw r26,r22
 add r26,r24
 adc r27,r1
 ld r24,X
 and r24,r19
 ret
.size PO_NativeForegroundSRAM_Patch,.-PO_NativeForegroundSRAM_Patch
.section .progmem.data.NativeForegroundPatchMasks,"a",@progbits
.Lfp_bits:
 .byte 1,2,4,8,16,32,64,128
