#include <avr/io.h>
.macro ic_need condition,target
 \condition .Lic_ok_\@
 rjmp \target
.Lic_ok_\@:
.endm
.section .text.PO_NativeImmutableCommands_Push,"ax",@progbits
.global PO_NativeImmutableCommands_Push
.type PO_NativeImmutableCommands_Push,@function
PO_NativeImmutableCommands_Push:
 mov r0,r24
 or r0,r25
 ic_need brne,.Lic_leaf_zero
 mov r0,r22
 or r0,r23
 ic_need brne,.Lic_leaf_zero
 .irp reg,2,3,4,5,6,7,28,29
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
 movw r30,r24
 ldd r18,Z+42
 tst r18
 ic_need breq,.Lic_phase
 ldd r18,Z+43
 cpi r18,1
 ic_need breq,.Lic_phase
 ld r18,Z
 ldd r19,Z+1
 or r18,r19
 ic_need brne,.Lic_format
 ldd r18,Z+2
 ldd r19,Z+3
 or r18,r19
 ic_need brne,.Lic_format
 ldd r6,Z+44
 ldi r18,144
 cp r6,r18
 ic_need brlo,.Lic_format
 movw r30,r4
 ldd r18,Z+8
 subi r18,16
 cpi r18,128
 ic_need brlo,.Lic_format
 ldd r18,Z+4
 ldd r19,Z+5
 mov r0,r18
 or r0,r19
 ic_need brne,.Lic_format
 cpi r19,64
 ic_need brlo,.Lic_format
 ldd r18,Z+6
 ldd r19,Z+7
 mov r0,r18
 or r0,r19
 ic_need brne,.Lic_format
 cpi r19,128
 ic_need brlo,.Lic_format
 call PO_NativeImmutableCommands_Admitted
 tst r24
 ic_need brne,.Lic_zero
 movw r30,r2
 ld r24,Z
 ldd r25,Z+1
 movw r30,r4
 ld r20,Z
 ldd r21,Z+1
 ldd r22,Z+2
 ldd r23,Z+3
 movw r18,r28
 subi r18,lo8(-1)
 sbci r19,hi8(-1)
 call PO_NativeImmutableSources_Address
 tst r24
 ic_need brne,.Lic_format
 ldd r18,Y+1
 std Y+5,r18
 ldd r18,Y+2
 std Y+6,r18
 ldd r18,Y+3
 andi r18,1
 ror r18
 clr r18
 ror r18
 movw r30,r4
 ldd r19,Z+8
 subi r19,16
 or r18,r19
 std Y+7,r18
 tst r6
 brne .Lic_emit
 movw r30,r2
 ldd r18,Y+5
 std Z+14,r18
 ldd r18,Y+6
 std Z+15,r18
 ldd r18,Y+7
 std Z+16,r18
 rjmp .Lic_previous
.Lic_emit:
 movw r24,r2
 movw r22,r28
 subi r22,lo8(-5)
 sbci r23,hi8(-5)
 ldi r20,21
 mov r18,r6
 dec r18
 clr r19
 call PO_NativeImmutableCommands_Emit
 tst r24
 ic_need brne,.Lic_zero
.Lic_previous:
 movw r30,r4
 movw r26,r2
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
 movw r30,r2
 inc r6
 std Z+44,r6
 movw r24,r2
 call PO_NativeImmutableCommands_Admitted
 rjmp .Lic_return
.Lic_phase:
 ldi r18,4
 rjmp .Lic_fail
.Lic_format:
 ldi r18,1
.Lic_fail:
 movw r30,r2
 std Z+42,r18
 std Z+43,r1
.Lic_zero:
 ldi r24,0
.Lic_return:
 adiw r28,7
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 .irp reg,29,28,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
.Lic_leaf_zero:
 ldi r24,0
 ret
.size PO_NativeImmutableCommands_Push,.-PO_NativeImmutableCommands_Push
